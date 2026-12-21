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

MUSIC_PLATFORMS ?= linux/amd64,linux/arm64
IMAGE := $(HUB)/$(MUSIC_IMAGE):$(TAG)

.PHONY: docker docker.build docker.build.agent docker.push

docker: docker.build

docker.build.agent: build
	docker build $(AGENT_BUILD_ARGS) -t $(IMAGE) .

docker.build: docker.build.agent
	docker build -f Dockerfile.agentless -t $(IMAGE)-agentless .

# Only the instrumented images run in the Compose agent scenario. The agentless
# Java images still depend on an AMD64-only JRE.
docker.push: build
	docker buildx build --platform $(MUSIC_PLATFORMS) --push $(AGENT_BUILD_ARGS) -t $(IMAGE) .
	docker buildx build --push -f Dockerfile.agentless -t $(IMAGE)-agentless .
