/*
 * Licensed to the Apache Software Foundation (ASF) under one
 * or more contributor license agreements.  See the NOTICE file
 * distributed with this work for additional information
 * regarding copyright ownership.  The ASF licenses this file
 * to you under the Apache License, Version 2.0 (the
 * "License"); you may not use this file except in compliance
 * with the License.  You may obtain a copy of the License at
 *
 *   http://www.apache.org/licenses/LICENSE-2.0
 *
 * Unless required by applicable law or agreed to in writing,
 * software distributed under the License is distributed on an
 * "AS IS" BASIS, WITHOUT WARRANTIES OR CONDITIONS OF ANY
 * KIND, either express or implied.  See the License for the
 * specific language governing permissions and limitations
 * under the License.
 *
 */
const express = require('express');
const axios = require('axios');
const { default: agent } = require('skywalking-backend-js');
const agentName = process.env.SW_AGENT_NAME_SERVER || 'agent::app'

// @feature: nodejs-agent-backend;
agent.start({
    serviceName: agentName,
    maxBufferSize: 1000,
    traceIgnorePath: '/health',
});

const PORT = process.env.PORT || 80;
const GATEWAY = process.env.GATEWAY || 'gateway';

const app = express();

app.get('/homepage', async (req, res) => {
    // The SkyWalking agent propagates its own sw8 header; the mesh's Envoy sidecars propagate W3C trace context and
    // B3, which the app has to carry across itself for a mesh trace to continue past this hop.
    const headers = {};
    for (const header of ['traceparent', 'tracestate', 'x-b3-traceid', 'x-b3-spanid', 'x-b3-parentspanid', 'x-b3-sampled', 'x-b3-flags']) {
        if (req.headers[header]) {
            headers[header] = req.headers[header];
        }
    }

    // Express 4 does not catch a rejected handler, and Node exits on an unhandled rejection: answer the failure
    // instead, so a gateway that is not up yet, or that fails once, does not stop the app.
    try {
        const top = await axios.get(`http://${GATEWAY}/songs/top`, { headers });
        const rcmd = await axios.get(`http://${GATEWAY}/rcmd`, { headers });

        res.json({
            top: top.data,
            rcmd: rcmd.data,
        });
    } catch (err) {
        console.error(`GET /homepage failed: ${err.message}`);
        res.status(502).json({ error: err.message });
    }
});

app.get('/health', async (req, res) => {
    res.json({healthy: true});
});

app.listen(PORT, () => {
    console.log(`Server listening on ${PORT}`);
});
