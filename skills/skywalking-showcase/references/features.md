# Showcase features

Every feature is a `FEATURE_FLAGS` entry. A platform accepts only its own names: Docker Compose reads
`deploy/platform/docker/docker-compose.<feature>.yaml`, Kubernetes runs the `feature-<feature>` target of
`deploy/platform/kubernetes/Makefile`. The two default lists are `FEATURE_FLAGS ?=` in
`deploy/platform/docker/Makefile.in` and `deploy/platform/kubernetes/Makefile.in`; read them from the checkout
rather than from here, since they change.

The full description of each feature, with its caveats, is the Features table of `docs/readme.md`.

## Core: pick these first

| Feature | Docker | Kubernetes | What it deploys |
|---|---|---|---|
| `single-node` | yes | yes | One OAP node and the Horizon UI. Exactly one of `single-node` and `cluster`. |
| `cluster` | yes | yes | Two OAP nodes and the Horizon UI. The Docker default. |
| `banyandb` | in `single-node` / `cluster` | yes | BanyanDB storage. On Kubernetes exactly one of `banyandb`, `elasticsearch`, `postgresql`. |
| `elasticsearch`, `postgresql` | no | yes | Other storage instead of BanyanDB. |
| `agent` | yes | no | The music application with SkyWalking agents: Java, Python, Node.js, Go and the browser. |
| `java-agent-injector` | no | yes | The music application on Kubernetes, the Java agent injected by SWCK. Installs cert-manager. |

The smallest useful Showcase is `single-node,agent` on Docker and `single-node,banyandb,java-agent-injector` on
Kubernetes.

## Scenarios: add what the user asks for

| Group | Feature | Docker | Kubernetes | Shows |
|---|---|---|---|---|
| OpenTelemetry | `otlp-trace` | yes | yes | The OpenTelemetry Astronomy Shop, traced over OTLP: service metrics, topology, the virtual database, cache and MQ layers, TraceQL. About 4 to 5 GB more memory. |
| OpenTelemetry | `otlp-trace-practices` | yes | no | Six small topology cases traced by OpenTelemetry alone: gateways, a canary, Kafka, RabbitMQ, PostgreSQL. |
| Databases | `mysql-monitor` | yes | yes | MySQL with a load generator, and its metrics; its slow logs on Kubernetes only. |
| Databases | `postgresql-monitor` | yes | yes | PostgreSQL with a load generator, and its metrics; its slow logs on Kubernetes only. |
| Databases | `elasticsearch-monitor` | yes | with `elasticsearch` storage | Elasticsearch metrics. |
| Databases | `mongodb-monitor` | yes | yes | MongoDB metrics. |
| Databases | `banyandb-monitor` | yes | with `banyandb` storage | BanyanDB's own metrics. |
| Messaging | `activemq-monitor` | with `agent` | yes | ActiveMQ metrics; the broker belongs to the music application on Docker. |
| Messaging | `rocketmq-monitor`, `pulsar-monitor` | yes | yes | The broker's metrics. |
| Messaging | `rabbitmq-monitor` | yes | yes | RabbitMQ metrics. |
| Gateways | `nginx-monitor` | yes | yes | Nginx metrics and logs. |
| Gateways | `apisix-monitor` | with `agent` | yes | APISIX metrics; on Docker it scrapes the music application's gateway. |
| Infrastructure | `vm-monitor` | yes | yes | Two simulated hosts reporting their metrics. |
| Infrastructure | `event` | yes | yes | Events; on Kubernetes, also the Kubernetes event exporter. |
| Infrastructure | `so11y` | yes | yes | SkyWalking's self-observability. |
| Infrastructure | `kubernetes-monitor`, `istiod-monitor` | no | yes | Kubernetes cluster and Istio control plane metrics. `istiod-monitor` installs Istio. |
| Visualization | `grafana` | yes | yes | Grafana with SkyWalking dashboards, logs and TraceQL search. |
| Collection | `satellite` | yes | yes | SkyWalking Satellite load-balancing the telemetry to OAP. |
| Service mesh | `als` | no | yes | Istio access-log analysis. Installs Istio; needs `istioctl`. |
| Service mesh | `mesh-with-agent` | no | with `istiod-monitor` or `als` | Services with agents in the mesh. It installs no Istio itself. |
| Service mesh | `cilium` | no | yes | Cilium service traffic. Installs or upgrades Cilium with the pinned `cilium` CLI, even with `DEBUG=true`, and undeploy uninstalls it: never on a cluster that already runs Cilium. |
| Profiling | `trace-profiling` | no | yes | Trace profiling tasks for the Java and Python agents. |
| Profiling | `rover` | no | yes | eBPF process discovery with Rover. Its bundled profiling tasks profile the Envoy sidecars, so add `istiod-monitor` or `als` for them. |
| AI | `asz` | no | yes | The AI Sessionizer, feeding the `AI_AGENT` layer one generated Claude Code conversation every 30 minutes. |
| Analysis | `flink-monitor` | yes | yes | Flink metrics. |
| Analysis | `r3`, `baseline` | no | yes | R3 URL recognition, SkyPredictor metric baselines. |
| Alerting | `prometheus` | yes | with `banyandb` for the rules | Prometheus with the BanyanDB alerting rules and an Alertmanager. Not in the defaults. On Kubernetes it upgrades an existing `prometheus` release, and without `banyandb` that upgrade clears its alerting rules: read `docs/readme.md` first. |
| Alerting | `prometheus-slack` | yes | yes | Sends the alerts to Slack. Needs `prometheus`, and a Slack bot token: exported as `PROMETHEUS_SLACK_TOKEN` on Docker, the Secret `alertmanager-slack` in `monitoring` on Kubernetes. |
| Storage | `banyandb-tail-sampling` | with `single-node`, listed after it | built in with `banyandb` | BanyanDB's trace tail-sampling plugin. Its compose file overrides `single-node`'s BanyanDB. |
| Storage | `banyandb-backup` | no | with `banyandb` storage | BanyanDB backup sidecars and restore init containers. |

## Sizing

- The full Showcase needs up to 8 CPU cores and 32 GB of memory.
- `otlp-trace` adds about 4 to 5 GB.
- With less, start from the smallest set above and add only what the user asked for. `single-node` is lighter
  than `cluster`.

## Addresses after a Docker deploy

| What | Address | Feature |
|---|---|---|
| Horizon UI | http://localhost:8081 | `single-node` or `cluster` |
| Horizon MCP | http://localhost:8081/api/mcp | `single-node` or `cluster` |
| The music application's page | http://localhost:9090/index.html | `agent` |
| Grafana | http://localhost:3000 | `grafana` |
| Astronomy Shop | http://localhost:8088 | `otlp-trace` |
| Prometheus, Alertmanager | http://localhost:9091, http://localhost:9093 | `prometheus` |

Sign in to Horizon as `skywalking` / `skywalking`, or `admin` / `admin`. Both are publicly known demo accounts.

## Addresses after a Kubernetes deploy

Nothing is exposed by default. Port-forward, using `NAMESPACE` (`skywalking-showcase`) and `RELEASE` (`demo`)
from `deploy/platform/kubernetes/Makefile.in`:

```shell
kubectl -n skywalking-showcase port-forward svc/demo-ui 8081:80
kubectl -n sample-services port-forward svc/frontend 9090:80             # the music application
kubectl -n skywalking-showcase port-forward svc/grafana 3000:3000        # with grafana
kubectl -n otel-demo port-forward svc/frontend-proxy 8088:8080           # with otlp-trace
kubectl -n monitoring port-forward svc/prometheus-server 9091:80         # with prometheus
kubectl -n monitoring port-forward svc/prometheus-alertmanager 9093:9093 # with prometheus
```

Each is then at its address on Docker, the music application's page included.
