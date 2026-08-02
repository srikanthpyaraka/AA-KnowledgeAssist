# ADT Enterprise Agent Assist Code Bundle

This repository contains the complete implementation for **ADT Security's Real-Time Agent Assist Integration**.

## Contents
1. `cloud-run-session/`: FastAPI service handling CTI notifications, Ribbon SBC REST signaling, and Ticket-Granting Auth.
2. `gke-ui-connector/`: FastAPI WebSockets server running on GKE for streaming low-latency suggestions to Salesforce.
3. `crf-worker/`: Custom Routing Fabric Python worker consuming Pub/Sub events and routing them to Redis.
4. `salesforce/`: Apex controller and Lightning Web Component (LWC) for Salesforce Service Cloud.
5. `k8s/`: Single-domain Ingress definition for `agent-assist.adt.com`.

## Quick Start
1. Deploy `cloud-run-session` to Google Cloud Run.
2. Build and deploy `gke-ui-connector` and `crf-worker` to GKE.
3. Deploy Salesforce LWC and Apex Controller to your Salesforce Service Cloud instance.
4. Apply Kubernetes `ingress.yaml` under domain `agent-assist.adt.com`.
