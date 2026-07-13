# 17. sync wave·hook — 순서가 필요한 배포를 어떻게 단계로 나누는가

한 Application 안에 CRD, 그 CRD를 처리하는 operator, operator에 의존하는 앱이 함께 들어 있습니다. Argo CD가 이걸 한꺼번에 `kubectl apply`하듯 밀어 넣으면 문제가 생깁니다 — CRD가 아직 등록되기 전에 그 CRD의 커스텀 리소스(`kind: Cache`)를 만들려 하면 "그런 타입 없음"으로 거부되고, operator가 뜨기 전에 앱이 먼저 떠 버립니다. 매니페스트에는 순서가 없는데, 배포에는 순서가 필요한 상황입니다. Argo CD의 답이 **sync wave**입니다 — 각 리소스에 `argocd.argoproj.io/sync-wave` 숫자를 붙이면, Argo CD가 낮은 wave부터 적용하고 그 wave가 Healthy해질 때까지 기다린 뒤 다음 wave로 넘어갑니다. 그리고 sync 자체를 **phase**(PreSync → Sync → PostSync)로 나눠, "sync 전에 DB 마이그레이션", "sync 후에 스모크 테스트" 같은 일회성 작업을 **hook**으로 끼워 넣습니다. 이 편은 CRD → operator → app 매니페스트에 wave를 붙여 적용 순서가 어떻게 정해지는지 로컬에서 확인하고, PreSync·PostSync·SyncFail hook이 sync의 어느 지점에 붙는지를 정리합니다. 산출물은 "순서 없는 매니페스트 묶음을 wave로 단계화한 경험"과 "phase와 hook의 지도를 그린 상태"입니다.

## 핵심 다이어그램

```mermaid
flowchart LR
    subgraph SYNC["한 번의 sync"]
        direction LR
        PRE["PreSync\ndb-migrate Job"]
        subgraph MAIN["Sync 단계 — wave 순서"]
            direction TB
            W2["wave -2\nNamespace"] --> W1["wave -1\nCRD"] --> W0["wave 0\noperator"] --> Wp1["wave 1\nCache·web"]
        end
        POST["PostSync\nsmoke-test Job"]
        PRE --> MAIN --> POST
    end
    POST -->|성공| DONE["Synced/Healthy"]
    MAIN -.->|실패| FAIL["SyncFail\nnotify Job"]
```

- **phase는 sync를 세 구간으로 나눈다.** `PreSync`(본 배포 전) → `Sync`(리소스 적용) → `PostSync`(배포 후). 어느 단계에서든 실패하면 `SyncFail`이 실행된다. hook은 Job을 이 구간 경계에 붙이는 장치다.
- **wave는 Sync 단계 안의 순서다.** 각 리소스의 `sync-wave` 숫자(기본 0)가 작을수록 먼저다. Argo CD는 한 wave의 리소스를 모두 적용하고 **Healthy해질 때까지 기다린 뒤** 다음 wave로 간다 — 그래서 CRD가 등록된 다음에야 그 커스텀 리소스가 만들어진다.
- **wave는 순서지 병렬 제어가 아니다.** 같은 wave의 리소스들은 함께 적용된다. 순서가 중요한 것들만 wave로 벌리고, 나머지는 기본 wave에 둔다.
- **hook은 phase에 붙는 일회성 작업이다.** `db-migrate`는 PreSync(앱 뜨기 전에 스키마를 올려둔다), `smoke-test`는 PostSync(다 뜬 뒤 검증), `notify-failure`는 SyncFail(실패했을 때만). `hook-delete-policy`로 끝난 Job을 정리한다.

아래 시연이 이 순서를 한 줄씩 손으로 확인합니다.

## 사전 준비물

이 실습은 **macOS** 환경을 기준으로 합니다. wave 정렬은 클러스터 없이 매니페스트만으로 확인합니다.

- **git·awk** — macOS 기본 제공. `awk --version` 대신 `echo | awk '{print "ok"}'`가 `ok`를 찍으면 됩니다.
- 매니페스트는 이 디렉터리의 `manifests/`에 있습니다.

## 여기서 직접 확인할 수 있는 것

### 순서 없는 매니페스트에 wave를 붙인다

`manifests/waves.yaml`은 한 파일에 다섯 리소스가 들어 있습니다 — Namespace, CRD(`caches.demo.rosa.dev`), operator Deployment, 그 CRD의 커스텀 리소스(`Cache`), 앱 Deployment. YAML에는 순서 개념이 없지만, 각 리소스에 `sync-wave`가 붙어 있습니다.

```bash
grep -E "^kind:|sync-wave:" manifests/waves.yaml | sed 's/ *#.*//'
```

```
kind: Namespace
    argocd.argoproj.io/sync-wave: "-2"
kind: CustomResourceDefinition
    argocd.argoproj.io/sync-wave: "-1"
kind: Deployment
    argocd.argoproj.io/sync-wave: "0"
kind: Cache
    argocd.argoproj.io/sync-wave: "1"
kind: Deployment
    argocd.argoproj.io/sync-wave: "1"
```

### Argo CD가 적용할 순서를 재현한다

Argo CD는 이 리소스들을 wave 숫자로 정렬해 낮은 것부터 적용합니다. 그 정렬을 그대로 흉내 내 봅니다 — 각 문서에서 `kind`·`name`·`wave`를 뽑아 wave로 정렬합니다.

```bash
awk '
/^---/ { if(kind!="") print wave"\t"kind"\t"name; kind="";name="";wave="0"; next }
/^kind:/ { kind=$2 }
/^  name:/ && name=="" { name=$2 }
/sync-wave:/ { gsub(/"/,"",$2); wave=$2 }
END { if(kind!="") print wave"\t"kind"\t"name }
' manifests/waves.yaml | sort -n -k1 | awk -F'\t' '{printf "wave %2s  %-28s %s\n",$1,$2,$3}'
```

```
wave -2  Namespace                    shop
wave -1  CustomResourceDefinition     caches.demo.rosa.dev
wave  0  Deployment                   cache-operator
wave  1  Cache                        shop-cache
wave  1  Deployment                   web
```

배포 순서가 `Namespace → CRD → operator → (Cache·web)`로 정해졌습니다. 이게 핵심입니다 — `Cache`는 wave 1이라 CRD(wave -1)가 API에 등록된 **다음에야** 만들어집니다. wave 없이 한꺼번에 적용했다면 `Cache`가 "unknown kind"로 거부됐을 겁니다. `Cache`와 `web`은 같은 wave 1이라 함께 적용됩니다 — 서로 순서를 강제할 필요가 없기 때문입니다. 순서가 필요한 경계에서만 wave를 벌리고, 나머지는 같은 wave에 두는 게 원칙입니다.

Argo CD는 여기에 한 가지를 더 합니다 — **wave 사이에서 Healthy를 기다립니다.** operator(wave 0)를 적용한 뒤 그 Deployment가 Available이 될 때까지 기다렸다가 wave 1로 넘어갑니다. 그래서 "operator가 준비된 다음 앱"이 지켜집니다. 정렬만 하는 게 아니라, 앞 단계가 살아난 걸 확인하고 다음으로 갑니다.

### hook이 phase의 어디에 붙는지 본다

wave가 Sync 단계 **안의** 순서라면, hook은 Sync 단계의 **앞뒤**에 일회성 작업을 붙입니다. `manifests/hooks.yaml`의 세 Job이 각각 다른 phase에 걸립니다.

```bash
grep -E "^  name:|hook:" manifests/hooks.yaml | sed 's/ *#.*//'
```

```
  name: db-migrate
    argocd.argoproj.io/hook: PreSync
  name: smoke-test
    argocd.argoproj.io/hook: PostSync
  name: notify-failure
    argocd.argoproj.io/hook: SyncFail
```

- **`db-migrate` (PreSync)** — 앱이 새 스키마를 기대하며 뜨기 전에, 마이그레이션을 먼저 끝내둔다. 이 Job이 성공해야 Sync 단계로 넘어간다.
- **`smoke-test` (PostSync)** — 모든 리소스가 Healthy가 된 뒤 `/healthz`를 찔러 배포가 실제로 응답하는지 검증한다.
- **`notify-failure` (SyncFail)** — sync가 도중에 실패했을 때만 실행돼 알림을 쏜다. 정상 경로에선 돌지 않는다.

한 가지 더 — `db-migrate`·`smoke-test`에는 `hook-delete-policy: HookSucceeded`가 붙어 있습니다.

```bash
grep -E "^  name:|hook-delete-policy:" manifests/hooks.yaml | sed 's/ *#.*//'
```

```
  name: db-migrate
    argocd.argoproj.io/hook-delete-policy: HookSucceeded
  name: smoke-test
    argocd.argoproj.io/hook-delete-policy: HookSucceeded
  name: notify-failure
```

hook Job은 그냥 두면 성공·실패한 Job 객체가 클러스터에 계속 쌓입니다. `HookSucceeded`는 성공한 Job을 sync 후 지워 뒷정리를 합니다(실패한 건 남겨 조사하게). `notify-failure`에는 delete-policy가 없어, 실패 알림 기록이 남습니다.

### wave와 hook은 함께 쓰인다

hook Job에도 sync-wave를 붙일 수 있습니다. 같은 PreSync 안에서 "먼저 백업 → 그다음 마이그레이션" 순서가 필요하면 두 PreSync hook에 wave -1, 0을 줍니다. 정리하면 Argo CD가 한 번의 sync에서 도는 순서는 이렇습니다.

```mermaid
flowchart TB
    S["sync 시작"] --> PRE["PreSync hook 실행\n(wave 순)"]
    PRE -->|성공| MAIN["Sync 단계\n리소스를 wave 순으로 적용,\nwave마다 Healthy 대기"]
    MAIN -->|성공| POST["PostSync hook 실행"]
    POST --> OK["Synced / Healthy"]
    PRE -->|실패| FAIL["SyncFail hook"]
    MAIN -->|실패| FAIL
```

PreSync가 실패하면 Sync 단계로 가지 않고 바로 SyncFail로 빠집니다 — 마이그레이션이 깨졌는데 앱을 올리지 않는, 원하는 안전장치입니다. wave는 "적용 순서", hook은 "언제 무엇을 추가로 실행" — 이 둘이 한 sync 안에서 위 그림처럼 맞물립니다.

## 이 편의 산출물

- 순서 개념이 없는 매니페스트 묶음(Namespace·CRD·operator·Cache·app)에 `argocd.argoproj.io/sync-wave`를 붙이고, wave로 정렬해 `Namespace → CRD → operator → (Cache·app)` 적용 순서를 로컬 `awk`로 재현한 경험. `Cache`가 CRD보다 뒤 wave여야 "unknown kind" 거부를 피한다는 걸 순서로 설명할 수 있는 상태.
- **wave 사이에서 Argo CD가 Healthy를 기다린다**는 것 — 정렬만이 아니라 앞 단계가 살아난 걸 확인하고 다음으로 넘어간다는 걸 이해한 상태. 그래서 같은 wave는 함께 적용되고, 순서가 필요한 경계에서만 wave를 벌린다는 원칙.
- sync가 **phase**(PreSync → Sync → PostSync, 실패 시 SyncFail)로 나뉘고, hook이 Job을 이 경계에 붙인다는 지도. `db-migrate`(PreSync)·`smoke-test`(PostSync)·`notify-failure`(SyncFail)가 각각 배포 전 준비·배포 후 검증·실패 알림을 맡는 구조를 읽을 수 있는 상태.
- `hook-delete-policy: HookSucceeded`가 성공한 hook Job을 정리해 객체가 쌓이지 않게 한다는 것, 그리고 wave와 hook이 한 sync 안에서 `PreSync → (Sync: wave 순·Healthy 대기) → PostSync`로 맞물린다는 것을 이해한 상태.
