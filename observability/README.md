# Observability

## 시리즈

| # | 주제 | 질문 | 주요 컴포넌트 |
|---|---|---|---|
| 1 | [왜 Observability인가 — Signals와 질문 가능성](./1-왜-Observability인가-Signals와-질문-가능성) | monitoring과 observability는 무엇이 다른가? | signals, context, correlation, RED, USE |
| 2 | [metric 데이터 모델](./2-metric-데이터-모델-숫자는-어떤-모양으로-저장되는가) | 숫자는 어떤 모양으로 저장되는가? | 시계열, label, counter/gauge/histogram, temporality, exemplars |
| 3 | [pull vs push](./3-pull-vs-push-Prometheus는-왜-앱을-긁어가는가) | Prometheus는 왜 앱을 긁어가는가(scrape)? | /metrics, exporter, ServiceMonitor, Pushgateway |
| 4 | [Prometheus 수집](./4-Prometheus-수집-스택을-어떻게-올리고-무엇을-scrape하는가) | 스택을 어떻게 올리고 무엇을 scrape하는가? | kube-prometheus-stack, scrape config, targets |
| 5 | [exporter·instrumentation](./5-exporter-instrumentation-노드-k8s-내-앱의-숫자는-어디서-나오는가) | 노드·k8s·내 앱의 숫자는 어디서 나오는가? | node-exporter, kube-state-metrics, client library, auto vs manual |
| 6 | [PromQL](./6-PromQL-시계열을-어떻게-묻는가) | 시계열을 어떻게 묻는가? | selector, rate/increase/irate, aggregation, histogram_quantile, vector matching |
| 7 | [recording rule](./7-recording-rule-무거운-쿼리를-미리-계산하기) | 무거운 쿼리를 어떻게 미리 계산하는가? | recording rule, 계산 캐시 |
| 8 | [remote write](./8-remote-write-장기-저장을-어떻게-준비하는가) | 장기 저장을 어떻게 준비하는가? | remote-write, queue, backpressure, retry, buffer |
| 9 | [Logs — Loki](./9-Logs-Loki-로그를-어떻게-모아-묻는가) | 로그를 어떻게 모아 묻는가? | Loki, Alloy, LogQL, label vs content |
| 10 | [Traces — OpenTelemetry](./10-Traces-OpenTelemetry-요청-하나가-서비스들을-어떻게-통과하는가) | 요청 하나가 서비스들을 어떻게 통과하는가? | OpenTelemetry, context propagation, trace_id/span_id, sampling, Tempo |
| 11 | [상관 (correlation)](./11-상관-correlation-세-신호를-한-사건에서-어떻게-오가는가) | 세 신호를 어떻게 한 사건에서 오가는가? | exemplar, trace-to-logs, metric-to-trace, 공통 label |
| 12 | [Grafana](./12-Grafana-신호를-어떻게-보고-공유하는가) | 신호를 어떻게 보고 공유하는가? | datasource, dashboard, 변수, provisioning |
| 13 | [Alertmanager](./13-Alertmanager-언제-누구에게-알리는가) | 언제·누구에게 알리는가? | alert rule, routing, grouping, deduplication, inhibition, silence |
| 14 | [SLO/SLI](./14-SLO-SLI-얼마나-깨져도-되는가를-숫자로-정하기) | "얼마나 깨져도 되는가"를 어떻게 숫자로 정하는가? | error budget, burn rate, SLI/SLO 종류 |
| 15 | [카디널리티·비용·샘플링](./15-카디널리티-비용-샘플링-왜-시계열이-폭발하고-비용이-터지는가) | 왜 시계열이 폭발하고 비용이 터지는가? | label budget, retention, downsampling, tail sampling |
