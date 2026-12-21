---
name: skywalking-showcase
description: Deploys the Apache SkyWalking Showcase (a demo music application, the OpenTelemetry Astronomy Shop and monitored middleware) on the user's own machine with Docker Compose or Kubernetes, investigates its live traces, metrics, logs and alarms through Horizon's MCP endpoint, and tears it down. Use when the user wants to try, demo or learn Apache SkyWalking, asks what the Showcase can install, or wants to deploy, query or remove the Showcase.
license: Apache-2.0
---

# SkyWalking Showcase

The [Showcase](https://github.com/apache/skywalking-showcase) shows Apache SkyWalking end to end: a music
application in four languages traced by SkyWalking agents, the OpenTelemetry Astronomy Shop, and databases, brokers
and gateways that SkyWalking monitors. This skill runs it on the user's machine and investigates it with them. Walk
the six steps in order; skip what the user already settled.

`scripts/` and `references/` below are in this skill's directory, next to this file.

## Ground rules

- **The user's machine, the user's say.** Before any command that starts, stops, changes or deletes something
  (`git clone`, `make deploy.*`, `make undeploy.*`, `chmod`, `claude mcp add`), show it and wait for the go-ahead.
  Reading and checking need no permission.
- **Kubernetes only on a fresh test cluster.** `undeploy` deletes the Showcase's releases and namespaces,
  `java-agent-injector` installs cert-manager for the whole cluster, and `cilium` installs or upgrades Cilium and
  uninstalls it on undeploy. Show `kubectl config current-context` and get an explicit yes before deploying
  anywhere that is not a throwaway cluster (kind, minikube, a new test cluster). Helm prefers `HELM_KUBECONTEXT`
  to the current context: if it is set to anything else, have the user unset it, for deploy and undeploy alike.
- **Remember what you deploy.** Undeploy needs the same platform, the same `FEATURE_FLAGS` and, on Kubernetes,
  the same cluster. Before the deploy starts, write them to `.showcase-skill-state` in the checkout root (it is
  ignored by git): `PLATFORM=docker` or `PLATFORM=kubernetes`, `FEATURE_FLAGS=...`, and on Kubernetes
  `KUBE_CONTEXT=<the current context>`. A deploy that fails halfway has still created things to undeploy. Read
  the file first whenever the user comes back to a Showcase.
- **No secrets in commands.** Only `prometheus-slack` needs one, a Slack bot token. On Docker the user exports
  `PROMETHEUS_SLACK_TOKEN`; on Kubernetes they first create the Secret `alertmanager-slack`, with the key
  `slack-bot-token`, in the `monitoring` namespace (`docs/readme.md` explains both).

## 1. Choose

When the user asks what the Showcase can install, answer from `references/features.md`: the core features first,
then the scenario groups, and say which are Kubernetes only. Keep it to one short list, then ask what they want to
see and on which platform. Docker Compose is the default; Kubernetes only when they have a cluster to spare.

When the user already said what they want, map it to feature names with the same file and go on.

## 2. Check

```shell
bash scripts/check-env.sh
```

It changes nothing. From its report:

- Docker Compose needs Docker with the `compose` plugin, `make` and `git`. Kubernetes needs `kubectl` with a
  reachable context, `helm`, `make` and `git`.
- On a `linux/arm64` Docker server, the default `agent` music application needs AMD64 images. If the plan includes
  `agent` or a monitor that needs it, explain the limitation before deploying. Offer `single-node,otlp-trace-practices,grafana`
  for OpenTelemetry traces instead, or an AMD64 Docker server for the music application. Confirm the choice with the user.
- Compare the memory with the plan. The full Showcase needs 8 CPU cores and 32 GB; on less, propose `single-node`
  and only the requested scenarios.
- If the Showcase's ports are already in use, a Showcase may be running. Check `.showcase-skill-state` and
  `docker ps`, and offer to use it (go to step 4) instead of deploying again.

## 3. Deploy

**The checkout.** Use the current directory if it is a Showcase checkout (it has `deploy/platform/docker`).
Otherwise ask where to put it, then:

```shell
git clone https://github.com/apache/skywalking-showcase.git
```

An existing checkout is updated with `git -C <dir> pull --ff-only`. Containers read their config files from the
checkout as an unprivileged user: if its files are private (`ls -l deploy/platform/docker/config` shows
`-rw-------`, from a `umask 077`), propose opening only the directories the containers mount:
`chmod -R a+rX deploy/platform/config deploy/platform/docker/config deploy/platform/docker/resource deploy/platform/docker/scripts`.

**The features.** Build `FEATURE_FLAGS` from the user's picks and these rules:

| Docker Compose | Kubernetes |
|---|---|
| Exactly one of `single-node` and `cluster`. | Exactly one of `single-node` and `cluster`. |
| `agent` deploys the music application; `activemq-monitor` and `apisix-monitor` need it. | `java-agent-injector` deploys the music application. |
| BanyanDB comes with `single-node` / `cluster`. | Exactly one storage: `banyandb`, `elasticsearch` or `postgresql`. |
| `prometheus` needs `single-node` or `cluster`. | `elasticsearch-monitor` needs `elasticsearch` storage; `banyandb-monitor`, `banyandb-backup` and tail sampling need `banyandb`. |
| Later compose files win: `banyandb-tail-sampling` only with `single-node`, listed after it. | Tail sampling is built in; there is no `banyandb-tail-sampling` flag. |
| **One collector.** The monitors marked "shared collector" in `references/features.md` all configure one `otel-collector`, and only the last one listed keeps its configuration. Deploy one of them, or use Kubernetes for several. | `mesh-with-agent` needs Istio: add `istiod-monitor` or `als`. |
| **Docker gaps.** Some monitors deploy but show nothing on Docker today ("Docker gaps" in `references/features.md`); say so and offer Kubernetes. | `cilium` changes the cluster's networking: never on a cluster that already runs Cilium. |

The defaults (`FEATURE_FLAGS ?=` in `deploy/platform/<platform>/Makefile.in`) are the full Showcase.

**The plan.** Show the platform, the features and why, the sizing, and the exact command, run from the checkout:

```shell
make deploy.docker FEATURE_FLAGS=single-node,agent,otlp-trace,mysql-monitor
make deploy.kubernetes FEATURE_FLAGS=single-node,banyandb,java-agent-injector,mysql-monitor
```

`DEBUG=true` on either prints what would be applied without applying it, with one exception: on Kubernetes the
`cilium` feature installs or upgrades Cilium even then.

**The run.** The first deploy pulls several GB of images, often more than ten minutes; run it in the background if
you can, and tell the user. Docker Compose returns once the containers are up, after the ones they depend on pass their health checks.
On Kubernetes, watch `kubectl -n skywalking-showcase get pods` until they run; the docs say to rerun
`make deploy.kubernetes` when a step times out. If the run fails, keep `.showcase-skill-state`: step 6 undeploys
what it created.

**Ready.** Horizon answers when `curl -s -o /dev/null -w '%{http_code}' http://localhost:8081/` prints `200` (on
Kubernetes, after the port-forward below). The load generators need a few more minutes before traces, metrics and
topology fill in.

## 4. Open

Give the user the addresses of what was deployed, from the tables at the end of `references/features.md`: Horizon
at http://localhost:8081, Grafana at http://localhost:3000, the Astronomy Shop at http://localhost:8088. Sign in as
`skywalking` / `skywalking`, or `admin` / `admin`; both are publicly known demo accounts. On Docker the music
application's web page is not published; its load generator drives it. On Kubernetes, start the port-forwards of
what was deployed first; they are listed in the same file, the music application's page among them.

## 5. Investigate

Horizon serves MCP at `http://localhost:8081/api/mcp`. The Showcase trusts one **publicly-known, read-only** token,
`hzn_c49735_JhYzD8RumtE1215Z3MW7fh3Wa1C2XHU`: it names the `skywalking` user capped to the `viewer` role, so it
reads no more than that user's public password does. Its hash is `deploy/platform/config/horizon/mcp-tokens.json`.

**From any agent, right away**, with `scripts/mcp.py` (Python 3, standard library):

```shell
python3 scripts/mcp.py tools                          # the tools and their arguments
python3 scripts/mcp.py call <tool> '{"arg": "value"}'  # one call
python3 scripts/mcp.py prompts                        # the root-cause playbooks
python3 scripts/mcp.py prompt latency                 # one playbook's method
```

**As a native MCP server**, when the user wants their agent to keep the connection. Claude Code:

```shell
claude mcp add --transport http skywalking-showcase http://localhost:8081/api/mcp \
  --header "Authorization: Bearer hzn_c49735_JhYzD8RumtE1215Z3MW7fh3Wa1C2XHU"
```

The tools appear in a new session. Other agents: add an HTTP MCP server with that URL and header, as their
documentation describes.

How to investigate:

- Start broad: the services of a layer, the alarms, the topology. The music application's services are in the
  `GENERAL` layer: `agent::frontend`, `agent::app`, `agent::gateway`, `agent::songs`, `agent::recommendation`
  and `agent::rating`; its browser app is `agent::ui` in the `BROWSER` layer.
- Follow a playbook for a question: `root-cause` is the master method, then `latency`, `errors-sla`,
  `saturation`, `middleware-remote`, `k8s` and `mesh`.
- Every data tool takes `windowMinutes` (default 60) and `step`. A fresh Showcase has minutes of data, not hours.
- Summarize what the data says, then point to the Horizon page that shows it, so the user can see it drawn.
- No MCP tool changes anything. To profile, propose the task and its parameters; the user starts it in Horizon's
  Profiling tab.

## 6. Clean up

With the platform and `FEATURE_FLAGS` from `.showcase-skill-state`, run from the checkout:

```shell
make undeploy.docker FEATURE_FLAGS=<the same flags>
make undeploy.kubernetes FEATURE_FLAGS=<the same flags>
```

On Kubernetes, first compare `kubectl config current-context` with `KUBE_CONTEXT`, and check that
`HELM_KUBECONTEXT` is unset; otherwise stop and ask, since undeploy acts on whatever cluster Helm and kubectl use.

Docker Compose removes only the containers of the features it is given, so other flags leave containers behind.
On Kubernetes, undeploy ignores Helm's errors, so check each release: `helm -n skywalking-showcase status demo`,
and with `otlp-trace` `helm -n otel-demo status otel-demo`, must answer `release: not found`. Any other answer, or
a cluster that cannot be reached, means it may still be there: keep `.showcase-skill-state` and try again. The
`prometheus` release and cert-manager stay. Then delete `.showcase-skill-state`, stop any port-forward, and remove the MCP server if one was
added (`claude mcp remove skywalking-showcase`).

## Troubleshooting

| Symptom | Cause and fix |
|---|---|
| A container exits reading a mounted file (`cannot be opened`, `permission denied`) | The checkout is private to its owner: open the mounted directories (step 3), then deploy again. |
| `port is already allocated` | Another Showcase or program holds the port: find it with `docker ps`, or stop it. |
| An image pull or a Kubernetes step times out | Run the same deploy again; it resumes. |
| A container is unhealthy | `docker ps -a`, then `docker logs <container>`; on Kubernetes, `kubectl describe pod` and `kubectl logs`. |
| MCP answers `401` | The token file is not mounted: the checkout predates this skill (`git pull`), or the deploy did not use its compose files. |
| MCP answers `503` | MCP is switched off in Horizon (`mcp.enabled`). |
| The tools return no data | The Showcase started minutes ago; wait for the load generators, or widen `windowMinutes`. |
| On Docker, one monitor's metrics are missing | It shares `otel-collector` with a monitor listed after it; see "One collector" in step 3. |

More: the Showcase documentation, `docs/readme.md` in the checkout, or
https://skywalking.apache.org/docs/skywalking-showcase/next/readme/.
