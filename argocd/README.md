# Argo CD

## 시리즈

| # | 주제 | 질문 | 주요 컴포넌트 |
|---|---|---|---|
| 1 | [왜 GitOps인가 — push vs pull](./1-왜-GitOps인가-push-vs-pull) | `kubectl apply`·CI push 배포의 한계는 무엇이고, 클러스터가 Git을 당겨오는 pull 모델은 무엇을 바꾸는가? | push vs pull, GitOps 4원칙, declarative, reconcile |
| 2 | [Argo CD 내부 구조](./2-Argo-CD-내부-구조-sync는-누가-수행하는가) | sync는 누가 수행하는가? | application-controller, repo-server, redis, api-server, dex |
| 3 | [Argo CD 설치와 첫 Application](./3-Argo-CD-설치와-첫-Application) | Argo CD를 어떻게 올리고, 첫 앱을 Git에서 어떻게 sync하는가? | install manifests, helm install, terraform helm_release, UI/CLI |
| 4 | [sync와 drift](./4-sync와-drift-self-heal-prune-diff) | desired(Git)와 live(cluster)가 어긋나면 어떻게 되는가? | sync, drift, self-heal, prune, diff |
| 5 | [Application 매니페스트](./5-Application-매니페스트-source-destination-project-syncPolicy) | Application은 무엇으로 이뤄지는가? | Application CRD, source, destination, project, syncPolicy |
| 6 | [Git Repository 구조](./6-Git-Repository-구조-mono-repo-folder-vs-branch-promotion) | 저장소를 어떻게 나누는가? | mono repo, repo per app/env, folder vs branch, promotion |
| 7 | [source 종류](./7-source-종류-plain-Helm-Kustomize-directory) | 같은 Application으로 무엇을 배포할 수 있는가? | plain manifests, Helm, Kustomize, directory |
| 8 | [sync 정책](./8-sync-정책-automated-selfHeal-prune-syncOptions) | sync를 어디까지 자동화하는가? | automated, selfHeal, prune, syncOptions |
| 9 | [Application Lifecycle](./9-Application-Lifecycle-revision-history-rollback-deletion-finalizer) | Application은 생성 이후 어떻게 진화하는가? | revision history, rollback, sync retry, deletion, finalizer |
| 10 | [내 chart를 Argo CD로](./10-내-chart를-Argo-CD로-배포하기) | 만든 chart를 어떻게 Application으로 배포하는가? | Helm as renderer, source.helm, Kustomize |
| 11 | [Config 전략](./11-Config-전략-환경별-values-Kustomize-overlays-multiple-sources) | 환경별 설정은 어디에 두는가? | Helm values, valueFiles, multiple sources, Kustomize overlays |
| 12 | [ApplicationSet](./12-ApplicationSet-generator-list-git-cluster-matrix-pullRequest) | 멀티 환경·멀티 클러스터에 같은 앱을 어떻게 펼치는가? | ApplicationSet, generator(list·git·cluster·matrix·pullRequest), template |
| 13 | [App of Apps 패턴](./13-App-of-Apps-패턴-앱을-앱으로-관리) | 앱이 수십 개가 되면 어떻게 앱을 앱으로 관리하는가? | root Application, 자식 Application, 계층 관리 |
| 14 | [AppProject](./14-AppProject-팀-환경-경계-멀티테넌시-RBAC-scope) | 팀·환경 경계를 어떻게 긋는가? | AppProject, source/destination 제한, RBAC scope, 멀티테넌시 |
| 15 | [Secret 관리](./15-Secret-관리-SOPS-sealed-secrets-External-Secrets-rotation) | Git에 평문 secret을 안 두고 어떻게 다루고 회전시키는가? | SOPS, sealed-secrets, External Secrets, rotation |
| 16 | [Image Update](./16-Image-Update-이미지-태그는-누가-올리는가) | 이미지 태그는 누가 올리는가? | Argo CD Image Updater, CI, Renovate |
| 17 | [sync wave·hook](./17-sync-wave-hook-순서가-필요한-배포) | 순서가 필요한 배포를 어떻게 단계로 나누는가? | sync-wave, resource hooks, PreSync·Sync·PostSync·SyncFail |
| 18 | [Sync Windows](./18-Sync-Windows-배포를-막아야-할-시간) | 배포를 막아야 할 시간이 있다면? | syncWindows, allow·deny, cron schedule, manualSync, timeZone |
