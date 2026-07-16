# 18. Sync Windows — 배포를 막아야 할 시간을 어떻게 정하는가

`syncPolicy.automated`를 켜면 Argo CD는 Git이 바뀔 때마다, live가 어긋날 때마다 알아서 sync합니다. 편리하지만 시간을 가리지 않습니다 — 금요일 저녁에 누가 매니페스트를 머지하면 그대로 배포되고, 야간 점검으로 DB를 내려둔 사이에도 앱이 다시 떠 버립니다. 자동 sync에 **시간 경계**를 걸어야 하는 상황입니다. Argo CD의 답이 **Sync Window**입니다 — AppProject에 `syncWindows` 목록을 두고, 각 window에 `kind`(allow·deny)·`schedule`(cron)·`duration`을 줍니다. `deny` window는 그 시간 동안 sync를 막고, `allow` window는 그 시간에만 sync를 허용합니다. 그리고 `manualSync` 플래그로 "자동 sync는 막되 사람이 직접 누르는 건 허용"을 구분합니다. 이 편은 deny·allow window를 AppProject에 붙여 특정 시각에 sync가 허용되는지 판정하는 규칙을 로컬에서 재현하고, deny가 allow보다 우선한다는 것과 manualSync가 무엇을 여는지를 정리합니다. 산출물은 "자동 sync 위에 시간 게이트를 얹은 경험"과 "allow·deny·manualSync의 판정 규칙을 그린 상태"입니다.

## 핵심 다이어그램

```mermaid
flowchart TB
    START["sync 시도\n(자동 또는 수동)"] --> HAS{"지금 열린\nwindow는?"}
    HAS -->|열린 게 없음| ALLOW["허용"]
    HAS -->|deny가 열림| MANUAL{"수동 sync이고\nmanualSync=true?"}
    MANUAL -->|예| ALLOW
    MANUAL -->|아니오| BLOCK["차단"]
    HAS -->|allow가 열림| ALLOW
    HAS -->|allow는 있는데\n지금은 다 닫힘| BLOCK
```

- **window는 AppProject에 정의된다.** Application이 아니라 Project 단위다. 한 window가 그 Project에 속한 여러 Application에 걸리고, `applications`·`namespaces`·`clusters` 셀렉터로 대상을 좁힌다.
- **deny는 막고, allow는 연다.** `deny` window는 열린 동안 sync를 차단한다(평소엔 허용). `allow` window는 정반대로 동작한다 — allow를 하나라도 정의하면 그 window가 열린 시간에만 sync가 허용되고, 나머지 시간은 전부 막힌다(화이트리스트).
- **deny가 allow를 이긴다.** 같은 시각에 allow와 deny가 함께 열려 있으면 deny가 우선해 차단한다.
- **manualSync는 수동 sync에만 열리는 문이다.** `deny` window에 `manualSync: true`를 주면, 자동 sync는 계속 막히지만 사람이 UI·CLI로 직접 누르는 sync는 통과한다. 자동 배포는 얼리고 긴급 수동 배포만 허용하는 장치다.

아래 시연이 이 판정을 한 줄씩 손으로 확인합니다.

## 사전 준비물

이 실습은 **macOS** 환경을 기준으로 합니다. window 판정은 클러스터 없이 매니페스트와 스크립트만으로 확인합니다.

- **git·python3** — `python3 --version`이 버전을 찍으면 됩니다(표준 라이브러리만 씁니다).
- 매니페스트와 재현 스크립트는 이 디렉터리의 `manifests/`에 있습니다.

## 여기서 직접 확인할 수 있는 것

### window는 Application이 아니라 AppProject에 붙는다

sync window는 개별 Application이 아니라 그 앱이 속한 **AppProject**에 선언합니다. `manifests/deny-window.yaml`은 `team-shop` Project에 두 개의 deny window를 답니다.

```bash
grep -E "kind:|schedule:|duration:|applications:|manualSync:" manifests/deny-window.yaml | sed 's/ *#.*//'
```

```
kind: AppProject
    - kind: deny
      schedule: '0 18 * * 5'
      duration: 6h
      applications: ['*']
      manualSync: false
    - kind: deny
      schedule: '0 22 * * *'
      duration: 8h
      applications: ['shop-*']
      manualSync: true
```

각 window는 네 가지로 이뤄집니다 — `kind`(allow·deny), `schedule`(창이 **열리는** 시각을 cron으로), `duration`(열려 있는 길이), 그리고 대상 셀렉터(`applications`·`namespaces`·`clusters`). 첫 window는 `0 18 * * 5`(매주 금요일 18:00)에 열려 6시간, 즉 자정까지 이 Project의 모든 앱(`*`) 배포를 막습니다. 둘째는 매일 22:00에 열려 8시간(다음 날 06:00까지), 이름이 `shop-`으로 시작하는 앱만 대상으로 합니다. cron은 창이 지속되는 구간이 아니라 **여는 순간**을 가리키고, 길이는 `duration`이 정합니다.

### deny window — 평소 허용, 창이 열린 동안만 차단

`manifests/cansync.py`는 Argo CD가 "이 시각에 sync를 허용할지" 판정하는 규칙을 그대로 옮긴 스크립트입니다. window의 cron·duration으로 지금 창이 열려 있는지 계산하고, allow·deny·manualSync 규칙을 적용해 허용/차단을 찍습니다.

```bash
python3 manifests/cansync.py
```

`team-shop`(deny window) 결과부터 봅니다.

```
[deny-window (team-shop)]
  2026-07-17 15:00 금 오후       auto    active: -                      → 허용
  2026-07-17 15:00 금 오후       manual  active: -                      → 허용
  2026-07-17 20:00 금 저녁       auto    active: deny(0 18 * * 5)       → 차단
  2026-07-17 20:00 금 저녁       manual  active: deny(0 18 * * 5)       → 차단
  2026-07-16 23:00 목 밤(점검)    auto    active: deny(0 22 * * *)       → 차단
  2026-07-16 23:00 목 밤(점검)    manual  active: deny(0 22 * * *)       → 허용
```

deny window의 성질이 그대로 드러납니다. 금요일 15:00엔 열린 창이 없어(`active: -`) 자동·수동 모두 **허용**됩니다 — deny window는 평소엔 아무 제약이 아닙니다. 금요일 20:00엔 금요일 저녁 창(`0 18 * * 5`)이 열려 있어 자동·수동 모두 **차단**됩니다. deny window는 정한 시간에만 문을 닫고, 그 밖에는 열어 둡니다.

### manualSync — 자동은 막고, 수동은 통과시킨다

위 결과의 마지막 두 줄이 핵심입니다. 목요일 23:00엔 야간 점검 창(`0 22 * * *`)이 열려 있는데, 같은 시각인데도 **auto는 차단, manual은 허용**입니다. 이 window에 `manualSync: true`가 붙어 있기 때문입니다.

```bash
grep -E "schedule:|manualSync:" manifests/deny-window.yaml | sed 's/ *#.*//'
```

```
      schedule: '0 18 * * 5'
      manualSync: false
      schedule: '0 22 * * *'
      manualSync: true
```

두 창의 차이가 이 한 줄입니다. 금요일 저녁 창은 `manualSync: false`라 사람이 눌러도 막히고(20:00 manual → 차단), 야간 점검 창은 `manualSync: true`라 자동 배포만 얼리고 사람이 판단한 수동 배포는 통과시킵니다(23:00 manual → 허용). "자동으로는 아무것도 나가지 말되, 온콜 담당자가 필요하면 손으로 내보낼 수 있게"가 이걸로 표현됩니다.

### allow window — 이 시간에만 허용하는 화이트리스트

`manifests/allow-window.yaml`은 정반대 방향입니다 — `team-core` Project에 평일 업무시간 allow window 하나만 둡니다.

```bash
grep -E "kind: allow|schedule:|duration:" manifests/allow-window.yaml | sed 's/ *#.*//'
```

```
    - kind: allow
      schedule: '0 9 * * 1-5'
      duration: 9h
```

`0 9 * * 1-5`(평일 09:00)에 열려 9시간, 18:00까지입니다. 판정을 봅니다.

```
[allow-window (team-core)]
  2026-07-17 11:00 금 업무중      auto    active: allow(0 9 * * 1-5)     → 허용
  2026-07-17 11:00 금 업무중      manual  active: allow(0 9 * * 1-5)     → 허용
  2026-07-17 20:00 금 저녁       auto    active: -                      → 차단
  2026-07-17 20:00 금 저녁       manual  active: -                      → 차단
  2026-07-18 11:00 토 낮        auto    active: -                      → 차단
  2026-07-18 11:00 토 낮        manual  active: -                      → 차단
```

deny와 논리가 뒤집혀 있습니다. 업무시간(금 11:00)엔 allow 창이 열려 허용되지만, 저녁(금 20:00)과 주말(토 11:00)엔 열린 창이 없어(`active: -`) **차단**됩니다. deny window에서는 `active: -`가 허용이었는데, allow window에서는 같은 `active: -`가 차단입니다. 이게 함정입니다 — **allow window를 하나라도 만들면 그 창 밖의 모든 시간이 막힙니다.** allow는 "이 시간에도 허용"이 아니라 "이 시간에**만** 허용"이라, 업무시간만 열려던 것이 24/7 자동 sync를 평일 낮 9시간으로 잘라 버립니다. deny로 막을 시간을 지정할지, allow로 열 시간을 지정할지를 반대로 고르면 정반대 결과가 나옵니다.

### deny가 allow보다 우선한다

allow와 deny를 한 Project에 함께 두면 어떻게 될까요. `manifests/precedence.yaml`은 종일 열린 allow(`0 0 * * *`, 24h) 위에 새벽 정비 deny(`0 2 * * *`, 2h)를 겹칩니다.

```bash
grep -E "kind:|schedule:|duration:" manifests/precedence.yaml | sed 's/ *#.*//'
```

```
kind: AppProject
    - kind: allow
      schedule: '0 0 * * *'
      duration: 24h
    - kind: deny
      schedule: '0 2 * * *'
      duration: 2h
```

allow가 종일 열려 있으니 언제든 허용될 것 같지만, 새벽 02:00~04:00엔 deny도 함께 열립니다.

```
[precedence (team-batch)]
  2026-07-17 12:00 낮          auto    active: allow(0 0 * * *)       → 허용
  2026-07-17 12:00 낮          manual  active: allow(0 0 * * *)       → 허용
  2026-07-17 03:00 새벽 정비      auto    active: allow(0 0 * * *), deny(0 2 * * *) → 차단
  2026-07-17 03:00 새벽 정비      manual  active: allow(0 0 * * *), deny(0 2 * * *) → 차단
```

낮 12:00엔 allow만 열려 허용됩니다. 새벽 03:00엔 allow와 deny가 **둘 다** 열려 있는데(`active: allow..., deny...`) 결과는 차단입니다 — **겹치면 deny가 이깁니다.** 그래서 "기본적으로 종일 허용하되, 딱 정비 시간만 막는다"를 allow 하나 + deny 하나로 표현할 수 있습니다. deny가 우선이라 열어 둔 위에 예외 구간을 덧그리는 방식이 성립합니다.

### 자동 sync 위에 얹히는 최종 게이트

`syncPolicy.automated`(자동 sync)·`selfHeal`(drift 자동 교정)이 켜져 있어도, sync window는 그보다 나중에 판정되는 **최종 게이트**입니다. 순서로 보면 이렇습니다.

```mermaid
flowchart LR
    TRIGGER["Git 변경 /\ndrift 감지"] --> AUTO{"automated·\nselfHeal 켜짐?"}
    AUTO -->|아니오| SKIP["대기"]
    AUTO -->|예| WINDOW{"sync window\n허용?"}
    WINDOW -->|허용| SYNC["sync 실행"]
    WINDOW -->|차단| HOLD["보류\n(창 닫힐 때까지)"]
```

자동 sync가 켜져 있어 배포를 하려 해도, deny 창이 열려 있으면 그 앞에서 멈춥니다. 창이 닫히면 그때 밀린 변경이 sync됩니다 — 변경을 버리는 게 아니라 시간만 미룹니다. 그래서 `automated: {selfHeal: true}`로 drift를 계속 되돌리는 앱이라도, 점검 창 동안엔 되돌림이 멈춰 사람이 내려둔 상태가 유지됩니다. 자동화를 켠 채로 "언제는 손대지 마라"를 선언하는 자리가 sync window입니다.

### 함정 — timeZone을 비우면 UTC로 해석된다

window의 `timeZone`을 지정하지 않으면 Argo CD는 cron을 **UTC로 해석**합니다. `schedule: '0 18 * * 5'`로 한국 금요일 저녁을 막으려 했는데 timeZone이 없으면, UTC 금요일 18:00 = 한국 토요일 03:00에 창이 열려 9시간 어긋납니다.

```bash
grep -E "schedule:|timeZone:" manifests/deny-window.yaml | sed 's/ *#.*//'
```

```
      schedule: '0 18 * * 5'
      timeZone: Asia/Seoul
      schedule: '0 22 * * *'
      timeZone: Asia/Seoul
```

세 매니페스트 모두 `timeZone: Asia/Seoul`을 명시해 이 어긋남을 막았습니다. 막으려는 시간대가 UTC가 아니면 `timeZone`을 반드시 적습니다.

> 실제 클러스터에서는 `kubectl -n argocd get appproject team-shop -o yaml`로 붙은 window를 확인하고, `argocd proj windows list team-shop`으로 지금 어떤 창이 활성인지 봅니다. 이 편은 그 판정 규칙을 클러스터 없이 재현했습니다.

## 이 편의 산출물

- sync window가 **AppProject에** 정의된다는 것 — Application이 아니라 Project 단위로 걸리고, `applications`·`namespaces`·`clusters` 셀렉터로 대상을 좁힌다는 구조를 읽을 수 있는 상태. 각 window가 `kind`·`schedule`(cron으로 여는 시각)·`duration`(열린 길이)으로 이뤄진다는 것.
- **deny와 allow의 방향이 반대**라는 것 — deny는 평소 허용하다 창이 열린 동안만 막고(`active: -`이면 허용), allow는 창이 열린 시간에**만** 허용하는 화이트리스트라(`active: -`이면 차단) 하나만 정의해도 나머지 시간이 전부 막힌다는 함정을 로컬 판정으로 확인한 경험.
- **manualSync가 수동 sync에만 열리는 문**이라는 것 — `deny` window에 `manualSync: true`를 주면 자동 배포는 계속 막히고 사람이 누르는 sync만 통과한다는 것을, 같은 시각 auto=차단·manual=허용으로 본 상태.
- **deny가 allow보다 우선**한다는 것 — 겹치면 deny가 이기므로 "종일 allow + 정비 시간만 deny"로 기본 허용 위에 예외 구간을 덧그릴 수 있다는 패턴. 그리고 sync window가 `automated`·`selfHeal` **뒤에 판정되는 최종 게이트**라, 창 동안엔 자동 sync·drift 교정이 보류되고 창이 닫히면 밀린 변경이 sync된다는 것.
- `timeZone`을 비우면 cron이 **UTC로 해석**돼 의도한 시간과 어긋난다는 함정, 그래서 대상 시간대를 명시해야 한다는 것을 이해한 상태.
