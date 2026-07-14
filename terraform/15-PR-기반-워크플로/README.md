# 15. PR 기반 워크플로

지금까지 모든 `terraform apply` 는 노트북에서 직접 돌렸습니다. 한 명이서 lab 을 만지는 동안에는 충분하지만, 사람이 둘 이상 되는 순간 한계가 드러납니다. 이번 편은 GitHub Actions + AWS OIDC 로 PR plan / merge apply / drift 감지를 묶은 표준 워크플로를 잡습니다.

## 왜 PR 기반인가

로컬 apply 의 한계는 셋입니다.

- **state 경합 / 자격증명 분산** — 누가 언제 어느 머신에서 apply 했는지 추적이 안 됩니다. lockfile 이 있어도 자격증명은 사람마다.
- **peer review 부재** — Terraform plan 은 변경의 진실. 그 plan 을 PR 에서 같이 못 보면 사실상 리뷰가 안 됩니다.
- **drift 누적** — 콘솔에서 누군가 손댄 변경, 다른 시스템(예: ASG · IAM Access Analyzer) 이 자동으로 만든 변경. 다음 apply 까지 모르고 지나갑니다.

PR 기반은 이 셋을 한 번에 잡습니다. plan 은 자동으로 PR 코멘트에, apply 는 main 머지 후에만, drift 는 cron 으로.

## 핵심 다이어그램

```mermaid
flowchart LR
    Dev[개발자] -->|PR 생성/업데이트| GH[GitHub]
    GH -->|pull_request| PR[plan workflow]
    PR -->|OIDC| AWSp[plan role<br>read-only]
    AWSp -->|terragrunt plan| PR
    PR -->|코멘트| GH
    Rev[리뷰어] -->|approve| GH
    GH -->|push to main| AP[apply workflow]
    AP -->|OIDC| AWSa[apply role<br>write]
    AWSa -->|terragrunt apply| AP

    Cron([cron]) -->|schedule| DR[drift workflow]
    DR -->|OIDC| AWSp
    DR -->|drift 발견 시 issue| GH
```

- **OIDC** — GitHub Actions 가 AWS 에 어떤 long-lived 자격증명도 두지 않고 token 으로 role 을 assume. PR/branch 단위로 권한 분리.
- **plan role** ≠ **apply role** — plan 은 ReadOnly, apply 만 write. PR 단계에서 write 권한 자체가 없어야 사고가 막힙니다.
- **drift workflow** — 주기적으로 `plan -detailed-exitcode` 를 돌려 변경이 감지되면 issue 를 엽니다.

## 사전 준비 — OIDC provider + 두 IAM role 부트스트랩

이 부트스트랩은 **한 번만** 만들고 손대지 않습니다. state 도 12편의 버킷 안에 두고 그 후로는 잊습니다.

```
/tmp/tf-lab-15/
└── bootstrap/
    └── github-oidc/
        ├── main.tf
        ├── variables.tf
        └── terragrunt.hcl
```

```bash
mkdir -p /tmp/tf-lab-15/bootstrap/github-oidc
cd /tmp/tf-lab-15/bootstrap/github-oidc
export AWS_PROFILE=rosa-lab
ACCOUNT=$(aws sts get-caller-identity --query Account --output text)

# 12편에서 만든 state 버킷이 없다면
aws s3api head-bucket --bucket "rosa-lab-tg-state-${ACCOUNT}" --profile rosa-lab >/dev/null 2>&1 \
  || aws s3 mb "s3://rosa-lab-tg-state-${ACCOUNT}" --region ap-northeast-2
```

```hcl
# main.tf
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

resource "aws_iam_openid_connect_provider" "github" {
  url             = "https://token.actions.githubusercontent.com"
  client_id_list  = ["sts.amazonaws.com"]
  # AWS provider 5.x 이상은 thumbprint 자동 갱신을 지원 — 빈 리스트로 둡니다
  thumbprint_list = []
}

data "aws_iam_policy_document" "plan_trust" {
  statement {
    effect  = "Allow"
    actions = ["sts:AssumeRoleWithWebIdentity"]
    principals {
      type        = "Federated"
      identifiers = [aws_iam_openid_connect_provider.github.arn]
    }
    condition {
      test     = "StringEquals"
      variable = "token.actions.githubusercontent.com:aud"
      values   = ["sts.amazonaws.com"]
    }
    condition {
      test     = "StringLike"
      variable = "token.actions.githubusercontent.com:sub"
      # PR plan · drift cron · workflow_dispatch 모두 허용
      values = [
        "repo:${var.github_repo}:pull_request",
        "repo:${var.github_repo}:ref:refs/heads/main",
      ]
    }
  }
}

data "aws_iam_policy_document" "apply_trust" {
  statement {
    effect  = "Allow"
    actions = ["sts:AssumeRoleWithWebIdentity"]
    principals {
      type        = "Federated"
      identifiers = [aws_iam_openid_connect_provider.github.arn]
    }
    condition {
      test     = "StringEquals"
      variable = "token.actions.githubusercontent.com:aud"
      values   = ["sts.amazonaws.com"]
    }
    condition {
      test     = "StringEquals"
      variable = "token.actions.githubusercontent.com:sub"
      # apply 는 main 브랜치 push 한정
      values = ["repo:${var.github_repo}:ref:refs/heads/main"]
    }
  }
}

resource "aws_iam_role" "plan" {
  name               = "rosa-lab-tg-plan"
  assume_role_policy = data.aws_iam_policy_document.plan_trust.json
}

resource "aws_iam_role" "apply" {
  name               = "rosa-lab-tg-apply"
  assume_role_policy = data.aws_iam_policy_document.apply_trust.json
}

# plan 은 ReadOnly + state 버킷 RW (lock 파일 작성용)
resource "aws_iam_role_policy_attachment" "plan_readonly" {
  role       = aws_iam_role.plan.name
  policy_arn = "arn:aws:iam::aws:policy/ReadOnlyAccess"
}

data "aws_iam_policy_document" "state_rw" {
  statement {
    effect    = "Allow"
    actions   = ["s3:GetObject", "s3:PutObject", "s3:DeleteObject", "s3:ListBucket"]
    resources = [
      "arn:aws:s3:::rosa-lab-tg-state-${data.aws_caller_identity.current.account_id}",
      "arn:aws:s3:::rosa-lab-tg-state-${data.aws_caller_identity.current.account_id}/*",
    ]
  }
}

data "aws_caller_identity" "current" {}

resource "aws_iam_policy" "state_rw" {
  name   = "rosa-lab-tg-state-rw"
  policy = data.aws_iam_policy_document.state_rw.json
}

resource "aws_iam_role_policy_attachment" "plan_state" {
  role       = aws_iam_role.plan.name
  policy_arn = aws_iam_policy.state_rw.arn
}

# apply 는 광범위 권한 — lab 한정. 운영에선 모듈이 쓰는 서비스로 줄여야 합니다
resource "aws_iam_role_policy_attachment" "apply_admin" {
  role       = aws_iam_role.apply.name
  policy_arn = "arn:aws:iam::aws:policy/AdministratorAccess"
}

output "plan_role_arn"  { value = aws_iam_role.plan.arn }
output "apply_role_arn" { value = aws_iam_role.apply.arn }
output "oidc_provider"  { value = aws_iam_openid_connect_provider.github.arn }
```

```hcl
# variables.tf
variable "github_repo" {
  type        = string
  description = "owner/repo — GitHub OIDC sub 클레임 매칭용"
}
```

```hcl
# terragrunt.hcl
include "root" {
  path = find_in_parent_folders("root.hcl")
}

terraform {
  source = "."
}

inputs = {
  github_repo = "ro-ssang/rosa-hands-on"
}
```

부트스트랩에는 12편의 root.hcl 이 필요합니다. 이미 그 트리가 있다면 그 안에 옮겨 두고, 없다면 12편의 root.hcl 을 같은 위치에 둡니다.

```bash
terragrunt apply
# plan_role_arn  = "arn:aws:iam::<account>:role/rosa-lab-tg-plan"
# apply_role_arn = "arn:aws:iam::<account>:role/rosa-lab-tg-apply"
```

두 role ARN 을 메모해 두면 workflow 에서 씁니다.

## workflow 3종

리포지토리 루트의 `.github/workflows/` 에 yaml 셋을 둡니다.

### `.github/workflows/terraform-plan.yml` — PR 시 plan

```yaml
name: terraform-plan

on:
  pull_request:
    paths:
      - 'terraform/**'
      - '.github/workflows/terraform-*.yml'

permissions:
  id-token: write       # OIDC token 발급
  contents: read
  pull-requests: write  # PR 코멘트 작성

concurrency:
  group: terraform-plan-${{ github.event.pull_request.number }}
  cancel-in-progress: true

jobs:
  plan:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          fetch-depth: 0  # diff 비교용

      - uses: aws-actions/configure-aws-credentials@v4
        with:
          role-to-assume: arn:aws:iam::<ACCOUNT>:role/rosa-lab-tg-plan
          aws-region: ap-northeast-2

      - uses: hashicorp/setup-terraform@v3
        with: { terraform_version: '1.9.0' }

      - name: setup terragrunt
        run: |
          curl -sSL https://github.com/gruntwork-io/terragrunt/releases/download/v0.66.0/terragrunt_linux_amd64 \
            -o /usr/local/bin/terragrunt
          chmod +x /usr/local/bin/terragrunt

      - name: 변경된 unit 찾기
        id: changed
        run: |
          BASE=${{ github.event.pull_request.base.sha }}
          CHANGED=$(git diff --name-only "$BASE" HEAD \
            | grep -E '^terraform/live/' \
            | awk -F/ '{ print $1"/"$2"/"$3"/"$4"/"$5 }' \
            | sort -u)
          echo "units<<EOF" >> "$GITHUB_OUTPUT"
          echo "$CHANGED" >> "$GITHUB_OUTPUT"
          echo "EOF" >> "$GITHUB_OUTPUT"

      - name: plan
        id: plan
        run: |
          : > /tmp/plan-summary.md
          while IFS= read -r unit; do
            [ -z "$unit" ] && continue
            echo "### \`$unit\`" >> /tmp/plan-summary.md
            echo '```' >> /tmp/plan-summary.md
            (cd "$unit" && terragrunt plan -no-color 2>&1) >> /tmp/plan-summary.md || true
            echo '```' >> /tmp/plan-summary.md
          done <<< "${{ steps.changed.outputs.units }}"

      - uses: actions/github-script@v7
        with:
          script: |
            const fs = require('fs');
            const body = fs.readFileSync('/tmp/plan-summary.md', 'utf8');
            await github.rest.issues.createComment({
              issue_number: context.issue.number,
              owner: context.repo.owner,
              repo: context.repo.repo,
              body: body || '_변경된 unit 없음_',
            });
```

### `.github/workflows/terraform-apply.yml` — main 머지 시 apply

```yaml
name: terraform-apply

on:
  push:
    branches: [main]
    paths:
      - 'terraform/**'

permissions:
  id-token: write
  contents: read

concurrency:
  group: terraform-apply         # 동시 실행 금지
  cancel-in-progress: false

jobs:
  apply:
    runs-on: ubuntu-latest
    environment: production       # GitHub Environment 의 manual approval 게이트
    steps:
      - uses: actions/checkout@v4
        with: { fetch-depth: 2 }

      - uses: aws-actions/configure-aws-credentials@v4
        with:
          role-to-assume: arn:aws:iam::<ACCOUNT>:role/rosa-lab-tg-apply
          aws-region: ap-northeast-2

      - uses: hashicorp/setup-terraform@v3
      - name: setup terragrunt
        run: |
          curl -sSL https://github.com/gruntwork-io/terragrunt/releases/download/v0.66.0/terragrunt_linux_amd64 \
            -o /usr/local/bin/terragrunt
          chmod +x /usr/local/bin/terragrunt

      - name: 변경된 unit 찾기
        id: changed
        run: |
          # merge commit 의 직전 SHA 와 비교
          CHANGED=$(git diff --name-only HEAD^ HEAD \
            | grep -E '^terraform/live/' \
            | awk -F/ '{ print $1"/"$2"/"$3"/"$4"/"$5 }' \
            | sort -u)
          echo "units<<EOF" >> "$GITHUB_OUTPUT"
          echo "$CHANGED" >> "$GITHUB_OUTPUT"
          echo "EOF" >> "$GITHUB_OUTPUT"

      - name: apply
        run: |
          while IFS= read -r unit; do
            [ -z "$unit" ] && continue
            echo "=== apply $unit ==="
            (cd "$unit" && terragrunt apply -auto-approve -no-color)
          done <<< "${{ steps.changed.outputs.units }}"
```

`environment: production` 은 Settings → Environments 에서 reviewer 를 지정하면 apply 단계 전 수동 approval 이 뜹니다. plan 과 apply 사이에 사람이 한 번 더 게이트.

### `.github/workflows/terraform-drift.yml` — drift cron

```yaml
name: terraform-drift

on:
  schedule:
    - cron: '0 0 * * 1-5'    # UTC 0시 = KST 9시, 평일
  workflow_dispatch:

permissions:
  id-token: write
  contents: read
  issues: write              # drift 발견 시 issue

jobs:
  drift:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: aws-actions/configure-aws-credentials@v4
        with:
          role-to-assume: arn:aws:iam::<ACCOUNT>:role/rosa-lab-tg-plan
          aws-region: ap-northeast-2
      - uses: hashicorp/setup-terraform@v3
      - name: setup terragrunt
        run: |
          curl -sSL https://github.com/gruntwork-io/terragrunt/releases/download/v0.66.0/terragrunt_linux_amd64 \
            -o /usr/local/bin/terragrunt
          chmod +x /usr/local/bin/terragrunt

      - name: plan-only with detailed-exitcode
        id: plan
        continue-on-error: true
        run: |
          cd terraform/live
          terragrunt run --all -- plan -detailed-exitcode -no-color > /tmp/drift.txt 2>&1
          echo "exitcode=$?" >> "$GITHUB_OUTPUT"

      - name: drift issue 열기
        if: steps.plan.outputs.exitcode == '2'
        uses: actions/github-script@v7
        with:
          script: |
            const fs = require('fs');
            const body = '```\n' + fs.readFileSync('/tmp/drift.txt', 'utf8').slice(0, 60000) + '\n```';
            await github.rest.issues.create({
              owner: context.repo.owner,
              repo: context.repo.repo,
              title: `[drift] ${new Date().toISOString().slice(0,10)}`,
              body,
              labels: ['drift'],
            });
```

`-detailed-exitcode` 는 plan 결과를 종료코드로 알려줍니다. **0 = 변경 없음, 1 = 에러, 2 = 변경 있음**. drift 정의를 이 한 옵션이 잡습니다.

## 여기서 직접 확인할 수 있는 것

### OIDC 가 어떻게 long-lived secret 을 대신하는가

`aws-actions/configure-aws-credentials@v4` 가 안에서 하는 일:

1. GitHub Actions runner 에 OIDC token 발급 요청 → audience `sts.amazonaws.com` 짜리 JWT 받음
2. AWS STS 의 `AssumeRoleWithWebIdentity` 를 그 JWT 로 호출
3. STS 가 IAM role 의 trust policy 의 조건(sub · aud) 을 검증
4. 통과하면 임시 자격증명(15분~1시간) 반환

GitHub 측 secret 도, AWS 측 access key 도 없습니다. token 은 한 워크플로 실행에만 유효.

### trust policy 의 sub 조건이 무엇을 가르나

`repo:ro-ssang/rosa-hands-on:pull_request` — PR 이벤트로 트리거된 workflow 만 매칭.
`repo:ro-ssang/rosa-hands-on:ref:refs/heads/main` — main 브랜치 push 로 트리거된 workflow 만.

apply role 의 trust 에서 PR 패턴을 빼면 PR workflow 는 절대 apply role 을 assume 하지 못합니다. **"PR 코드만 바꿔서 apply 우회"** 공격 경로를 IAM 단에서 차단.

### `aud` 검증이 빠지면 어떻게 되는가

`aud` 조건이 없으면 어떤 GitHub repo 의 OIDC token 으로도 assume 가능. 누군가 자기 repo 에서 token 을 받아 우리 role 을 assume 할 수 있습니다. **반드시** 같이 두는 두 조건.

### `terragrunt run --all -- plan -detailed-exitcode` 의 종료코드

```bash
# 로컬에서도 시험
cd terraform/live
terragrunt run --all -- plan -detailed-exitcode
echo $?
# 0 → drift 없음
# 2 → drift 있음 (콘솔에서 누가 손댐)
```

이 한 줄이 drift workflow 의 본체. 나머지는 결과 보고 issue 만 여는 wrapper.

## 운영 함정

### state lock 경합

같은 unit 에 PR plan 이 도는 동안 다른 PR / drift cron 이 같은 unit 을 건드리면 state lock 충돌이 납니다.

대응:
- `concurrency: terraform-apply` — apply 는 절대 동시 실행 금지
- PR plan 은 PR 번호로 group 해 같은 PR 의 두 번째 plan 만 cancel (cross-PR 동시 plan 은 허용 — 보통 다른 unit 이므로 안전)
- drift cron 은 빈도를 평일 1회 정도로

### plan 결과의 민감 데이터

`terraform plan` 출력은 변수 · output · 리소스 인자가 그대로 노출됩니다. 비밀번호 · API key 가 변수로 들어가면 plan 코멘트에 박힙니다.

대응:
- 민감 변수는 `sensitive = true` 표시 → plan 출력에서 `(sensitive value)` 로 마스킹
- 또는 PR 코멘트 본문을 마스킹하는 후처리 단계
- AWS Secrets Manager · SSM Parameter Store 의 secret 은 data source 가 아닌 resource attribute 로 참조하면 plan 단에서 값이 안 드러남

### apply role 의 권한 범위

`AdministratorAccess` 는 lab 한정. 실제로는 모듈이 만지는 서비스 한정으로 줄입니다. 한 apply role 이 모든 모듈 권한을 가지면 모듈 하나의 권한 사고가 전체로 번집니다.

회사 운영 패턴:
- 모듈/도메인별로 role 분리 (예: `apply-network`, `apply-data`, `apply-iam`)
- workflow 에서 unit 의 경로(`live/<env>/<region>/network/...`) 로 어떤 role 을 assume 할지 분기
- 또는 환경(prd) 만 별도 계정 + 별도 role

### `run --all` 의 의존성과 병렬

Terragrunt 의 `run --all` 은 DAG 를 만들어 의존을 먼저 처리하지만, 의존 없는 unit 은 병렬로 돕니다.

- plan 단계에선 병렬이 빠르지만, AWS API rate limit 에 걸릴 수 있습니다 (`--parallelism N` 으로 조절)
- apply 는 의존 + 권한 분리 + 비용 모두 고려. 변경된 unit 만 추리고, 그 안에서도 의존이 있으면 `run --all`, 없으면 unit 단위로 그냥 도는 게 단순합니다 (위 yaml 처럼)

### PR plan 과 실제 apply 의 drift

PR plan 시점과 merge → apply 시점 사이에 다른 PR 이 들어와 같은 자원을 바꿨다면 plan 과 apply 결과가 다릅니다.

- main 머지 직전에 plan 을 한 번 더 돌리는 단계 추가 (apply workflow 가 plan → apply 를 묶어 한 번에 처리)
- 또는 merge queue (GitHub) 로 같은 자원에 대한 PR 직렬화

## 시리즈 마무리

0편부터 15편까지 다룬 것을 한 번 정리합니다.

| 단계 | 다룬 것 |
|---|---|
| 1단계 (0~4) | Terraform 자체 — provider · resource · state · drift |
| 2단계 (5~10) | AWS 인프라 + 모듈화 + remote state + 라이프사이클 |
| 3단계 (11~15) | 멀티 환경 → Terragrunt → 모듈 의존성 → 멀티 리전 → PR 워크플로 |

여기서 멈춰도 회사 IaC 운영의 표준은 만질 수 있습니다. 다음 deepen 할 지점:

- **policy as code** — OPA / Sentinel / `terraform-compliance` 로 PR 단계에서 정책 위반 차단 (예: public S3 금지, 암호화 미설정 금지)
- **비용 가시화** — `infracost` 를 PR 코멘트에 같이 띄워 변경의 비용을 리뷰 시점에 보기
- **자원 import 자동화** — 콘솔/AWS API 로 생긴 자원을 Terraform 으로 흡수하는 routine (10편의 `import` + drift 검출 결과 활용)
- **모듈 레지스트리** — `modules/` 를 별도 repo 로 떼어내 semver tag 로 핀
- **state 분리 전략** — blast radius 가 큰 자원(VPC · IAM · DB) 은 별도 state 로 격리, terragrunt 의 `dependency` 로 묶기

이 다섯이 다음 사이클의 후보입니다. 작업 중 마주치는 문제부터 들어가면 됩니다.

## 부트스트랩 정리

OIDC provider + 두 role 은 운영용입니다. 시리즈를 더 만지지 않을 거면 정리:

```bash
cd /tmp/tf-lab-15/bootstrap/github-oidc
terragrunt destroy
```

state 버킷까지 비울 거라면:

```bash
ACCOUNT=$(aws sts get-caller-identity --query Account --output text)
aws s3 rb "s3://rosa-lab-tg-state-${ACCOUNT}" --force --profile rosa-lab
```

### 실습 폴더 정리

```bash
cd /tmp && rm -rf tf-lab-15
```
