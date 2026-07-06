# Kubernetes

## 시리즈

| # | 주제 | 질문 | 주요 컴포넌트 |
|---|---|---|---|
| 1 | [`ls` 한 줄에서 컨테이너까지](./1-ls에서-컨테이너까지) | 컨테이너는 결국 무엇인가? | 프로세스, /proc, 시스템콜, namespace, mount, cgroup |
| 2 | [이미지는 어떻게 프로세스가 되는가](./2-이미지는-어떻게-프로세스가-되는가) | 이미지는 어떻게 프로세스가 되는가? | OCI Image Spec, 레이어, OverlayFS, containerd, containerd-shim, runc, namespace, pivot_root |
| 3 | [`kind`로 시작하는 쿠버네티스 클러스터](./3-kind로-시작하는-쿠버네티스-클러스터) | 이 시리즈의 예제를 어디서 돌려볼까? | kind, kubectl, Pod |
| 4 | [`kubectl` 한 권](./4-kubectl-한-권) | 클러스터에 무엇을, 어디서, 어떻게 묻는가? | context, namespace, kubeconfig, krew, get·describe |
| 5 | [Pod 한 번 더 — 매니페스트와 lifecycle](./5-Pod-한-번-더-매니페스트와-lifecycle) | `kubectl run` 너머의 Pod는 무엇으로 이뤄지는가? | Pod spec, container, initContainer, phase, restartPolicy |
| 6 | [컨트롤 플레인과 노드 컴포넌트](./6-컨트롤-플레인과-노드-컴포넌트) | kube-apiserver·etcd·scheduler·controller-manager·kubelet은 각각 무엇인가? | kube-apiserver, etcd, scheduler, controller-manager, kubelet, kube-proxy |
| 7 | [Deployment와 ReplicaSet](./7-Deployment와-ReplicaSet) | Pod를 어떻게 자가 치유·롤링 업데이트하는가? | Deployment, ReplicaSet, selector, replicas, rolling update |
| 8 | [StatefulSet — identity 있는 Pod](./8-StatefulSet-identity-있는-Pod) | 순서·이름·스토리지가 필요한 앱은 어떻게 다루는가? | StatefulSet, 안정 네트워크 ID, volumeClaimTemplates, headless Service |
| 9 | [DaemonSet — 노드마다 한 대](./9-DaemonSet-노드마다-한-대) | 모든 노드 위에 같이 떠야 하는 워크로드는 어떻게 두는가? | DaemonSet, nodeSelector, tolerations, rolling update |
| 10 | [Job · CronJob — 완료를 목표로 하는 Pod](./10-Job-CronJob-완료를-목표로-하는-Pod) | 끝이 있는 작업, 정해진 시각의 작업은 어떻게 다루는가? | Job, CronJob, completions, parallelism, backoffLimit, schedule |
| 11 | [Service — ClusterIP · kube-proxy · Endpoint · CoreDNS](./11-Service-ClusterIP-kube-proxy-Endpoint-CoreDNS) | Pod IP가 바뀌어도 안정적인 진입점·이름은 어떻게 두는가? | Service, ClusterIP, kube-proxy, Endpoints, CoreDNS |
| 12 | [ConfigMap과 Secret](./12-ConfigMap과-Secret) | 설정·민감값을 이미지에서 어떻게 떼어내는가? | ConfigMap, Secret, env, envFrom, volume mount |
| 13 | [Ingress — HTTP 진입점](./13-Ingress-HTTP-진입점) | 외부에서 들어오는 HTTP를 어떻게 라우팅하는가? | Ingress, IngressClass, ingress controller, host/path rule, TLS |
| 14 | [쿠버네티스 reconcile loop](./14-쿠버네티스-reconcile-loop) | 선언한 상태는 어떻게 실제 상태가 되는가? | controller, desired vs current, watch, reconcile, control loop |
| 15 | [Volume · emptyDir — Pod 안 임시 저장](./15-Volume-emptyDir-Pod-안-임시-저장) | Pod 안 컨테이너 간에는 어떻게 데이터를 공유하는가? | Volume, emptyDir, volumeMounts, medium: Memory |
| 16 | [PV · PVC — Pod 밖 영속 저장](./16-PV-PVC-Pod-밖-영속-저장) | 컨테이너가 죽어도 남는 데이터를 어떻게 요청하는가? | PersistentVolume, PersistentVolumeClaim, accessModes, reclaimPolicy |
| 17 | [StorageClass · CSI](./17-StorageClass-CSI) | 클러스터마다 다른 디스크 종류를 어떻게 동적으로 뽑는가? | StorageClass, CSI driver, dynamic provisioning, provisioner |
| 18 | [requests / limits — 자원 예약](./18-requests-limits-자원-예약) | 스케줄러는 어떤 약속을 보고 Pod를 두는가? | requests, limits, QoS class, OOMKilled, CPU throttling |
| 19 | [HPA — Pod 수 자동 조절](./19-HPA-Pod-수-자동-조절) | Pod 수는 누가, 어떤 신호로 늘리는가? | HorizontalPodAutoscaler, metrics-server, target utilization |
| 20 | [VPA — Pod 크기 자동 조절](./20-VPA-Pod-크기-자동-조절) | Pod 크기는 누가, 어떻게 바꾸는가? | VerticalPodAutoscaler, recommender, updateMode |
| 21 | [스케줄링 — affinity · taints·tolerations · PDB](./21-스케줄링-affinity-taints-tolerations-PDB) | Pod를 어디에 둘지, 어떻게 안 옮길지 어떻게 정하는가? | nodeAffinity, podAffinity, taints, tolerations, PodDisruptionBudget |
| 22 | [Metrics — metrics-server · Prometheus 발판](./22-Metrics-metrics-server-Prometheus-발판) | 클러스터·Pod의 숫자를 어디서 모으는가? | metrics-server, kubectl top, Metrics API, Prometheus |
| 23 | [Logs — kubectl logs · stdout 수집](./23-Logs-kubectl-logs-stdout-수집) | 컨테이너 로그를 어디서 어떻게 모으는가? | kubectl logs, stdout/stderr, log rotation, node agent |
| 24 | [Events — kubectl describe · events](./24-Events-kubectl-describe-events) | 컨트롤 플레인이 무슨 일을 했는지 어디서 보는가? | Events, kubectl describe, reason/message, kubectl get events |
| 25 | [Troubleshooting — 장애 대응 루틴](./25-Troubleshooting-장애-대응-루틴) | 장애가 나면 어떤 순서로 보는가? | get → describe → logs → events → exec → debug |
| 26 | [Probe — liveness · readiness · startup](./26-Probe-liveness-readiness-startup) | Pod는 어떻게 "살아있다"고 신호하는가? | livenessProbe, readinessProbe, startupProbe, httpGet·exec·tcpSocket |
| 27 | [Rollout — Deployment Strategy](./27-Rollout-Deployment-Strategy) | 새 버전으로 어떻게 교체하고, 어떻게 되돌리는가? | RollingUpdate, Recreate, maxSurge·maxUnavailable, rollout undo·history |
| 28 | [RBAC — ServiceAccount · Role · 최소 권한](./28-RBAC-ServiceAccount-Role-최소-권한) | 누가 무엇을 할 수 있는지 어떻게 좁히는가? | ServiceAccount, Role, RoleBinding, ClusterRole, 최소 권한 |
| 29 | [SecurityContext · Pod Security](./29-SecurityContext-Pod-Security) | 컨테이너 권한을 어디까지 막을까? | securityContext, runAsNonRoot, capabilities, Pod Security Standards |
| 30 | [NetworkPolicy](./30-NetworkPolicy) | Pod 간 트래픽을 어떻게 가르는가? | NetworkPolicy, podSelector, ingress/egress, CNI |
