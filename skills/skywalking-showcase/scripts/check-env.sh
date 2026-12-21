#!/usr/bin/env bash
#
# Licensed to the Apache Software Foundation (ASF) under one
# or more contributor license agreements.  See the NOTICE file
# distributed with this work for additional information
# regarding copyright ownership.  The ASF licenses this file
# to you under the Apache License, Version 2.0 (the
# "License"); you may not use this file except in compliance
# with the License.  You may obtain a copy of the License at
#
#   http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing,
# software distributed under the License is distributed on an
# "AS IS" BASIS, WITHOUT WARRANTIES OR CONDITIONS OF ANY
# KIND, either express or implied.  See the License for the
# specific language governing permissions and limitations
# under the License.
#
# Reports what the Showcase can run on: the tools for Docker Compose and for Kubernetes, the CPU and memory
# Docker can use, the current kubectl context, and the host ports the Docker deploy publishes. It changes nothing.

line() { printf '%-22s %s\n' "$1" "$2"; }
have() { command -v "$1" >/dev/null 2>&1; }
version() { "$@" 2>/dev/null | head -n 1; }

echo "== Tools"
for tool in git make curl python3; do
  if have "$tool"; then line "$tool" "ok"; else line "$tool" "MISSING"; fi
done

echo
echo "== Docker Compose"
if ! have docker; then
  line docker "MISSING"
elif ! docker info >/dev/null 2>&1; then
  line docker "installed, but the daemon is not reachable"
else
  # The Docker daemon may be on a different architecture from the machine running this script.
  server=$(docker version --format '{{.Server.Version}} {{.Server.Os}}/{{.Server.Arch}}' 2>/dev/null)
  line docker "$server"
  case "$server" in
    *linux/arm64)
      line "agent (music app)" "requires AMD64 images; for native ARM64 tracing use single-node,otlp-trace-practices,grafana"
      ;;
  esac
  if docker compose version >/dev/null 2>&1; then
    line "docker compose" "$(docker compose version --short 2>/dev/null)"
  else
    line "docker compose" "MISSING (the Showcase runs 'docker compose')"
  fi
  cpus=$(docker info --format '{{.NCPU}}' 2>/dev/null)
  mem=$(docker info --format '{{.MemTotal}}' 2>/dev/null)
  if [ -n "$mem" ]; then mem_gb=$(( mem / 1024 / 1024 / 1024 )); else mem_gb="?"; fi
  line "docker resources" "${cpus:-?} CPUs, ${mem_gb} GB memory (the full Showcase needs 8 CPUs and 32 GB)"
  running=$(docker ps -q 2>/dev/null | wc -l | tr -d ' ')
  line "running containers" "$running"
fi

echo
echo "== Kubernetes"
if have kubectl; then
  ctx=$(kubectl config current-context 2>/dev/null)
  line kubectl "ok, context: ${ctx:-none}"
  if [ -n "$ctx" ]; then
    # A refusal (RBAC) and an unreachable cluster both fail; show kubectl's own reason.
    errors=$(mktemp)
    if nodes=$(kubectl get nodes --no-headers --request-timeout=5s 2>"$errors"); then
      line "nodes" "$(printf '%s\n' "$nodes" | grep -c .)"
    else
      line "nodes" "cannot list: $(tail -n 1 "$errors" | cut -c1-160)"
    fi
    rm -f "$errors"
  fi
else
  line kubectl "not installed"
fi
if have helm; then line helm "$(version helm version --short)"; else line helm "not installed"; fi
if have istioctl; then line istioctl "ok"; else line istioctl "not installed (needed by the als feature)"; fi

echo
echo "== Host ports used by a Docker deploy"
# Every host port a Docker feature publishes (deploy/platform/docker/docker-compose.<feature>.yaml), and that feature.
busy=""
for entry in 8081:single-node/cluster 11800:single-node 12800:single-node 3200:single-node 17913:single-node/cluster \
  2121:single-node/cluster 9090:agent 3000:grafana 8088:otlp-trace 9091:prometheus 9093:prometheus \
  9200:elasticsearch-monitor 8000:pulsar-monitor 6650:pulsar-monitor 8080:pulsar-monitor 8082:flink-monitor \
  9260:flink-monitor 9261:flink-monitor 15673:rabbitmq-monitor 15693:rabbitmq-monitor 9876:rocketmq-monitor \
  10911:rocketmq-monitor 10909:rocketmq-monitor 5557:rocketmq-monitor; do
  port=${entry%%:*}
  if (exec 3<>"/dev/tcp/127.0.0.1/$port") 2>/dev/null; then busy="$busy $port (${entry#*:})"; fi
done
if [ -n "$busy" ]; then
  line "in use" "${busy# }; a Showcase already running, or another program"
else
  line "in use" "none"
fi
