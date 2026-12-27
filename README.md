# Switch traffic between two releases

**Kubernetes fieldwork · 02 / 25 · Deliver and recover**  
[Suffyan Ali](https://github.com/Suffyan-Ali) · [All 25 projects](https://github.com/Suffyan-Ali/Suffyan-Ali/blob/main/KUBERNETES.md) · [Technical reference](https://kubernetes.io/docs/concepts/services-networking/service/)

Route new HTTP requests from blue to green with a Service selector, verify the response and switch back.

## The engineering problem

A storefront needs a fast way back after a release. Each version has its own Deployment and its own response text. A buyer Pod sends requests through one stable DNS name. We change only the Service selector, then use new HTTP connections to observe convergence.

~~~mermaid
flowchart TD
  C[Buyer] --> S[store Service]
  S -->|Initial and recovery| B[Blue]
  S -->|Promotion| G[Green]
~~~

## Read the implementation

- [lab.yaml](lab.yaml) defines `Deployment/blue`, `Deployment/green`, `Service/store`, `Pod/buyer`.
- [experiment.py](experiment.py) contains the live assertions and a deliberately broken in-memory example. **The stable Service starts on blue and both releases have distinct selectors.**
- [lab.py](lab.py) manages the isolated namespace, limits the wait time and stops on errors.

## 1. Run the offline test

On Ubuntu, use Python 3.10 or newer with venv and Git. Each repository stands alone.

~~~bash
git clone https://github.com/Suffyan-Ali/k8s-blue-green-switch.git
cd k8s-blue-green-switch
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install PyYAML==6.0.3
python3 lab.py test
~~~

Expect a passing rule and a rejected mutation. Open `regress()` to see which field changed. This test checks a specific design assumption without contacting a cluster.

## 2. Reproduce the experiment

Use Docker, [kind v0.33.0](https://kind.sigs.k8s.io/docs/user/quick-start/) and [kubectl](https://kubernetes.io/docs/tasks/tools/install-kubectl-linux/) 1.36. Run the following once for the series if you do not already have a dedicated `suffyan-labs` cluster. Cluster creation can change your active context. The runner always targets `kind-suffyan-labs`.

~~~bash
kind create cluster --name suffyan-labs --image kindest/node:v1.36.4@sha256:099e049362a1526b2db71494e1947aae99bd16290d7c895f2b7ea312e3cbfaed --wait 180s --config=- <<'EOF'
kind: Cluster
apiVersion: kind.x-k8s.io/v1alpha4
nodes:
- role: control-plane
- role: worker
- role: worker
EOF
~~~

From the repository directory, run the experiment once in a fresh namespace. Internet access is needed for the initial image pulls.

~~~bash
python3 lab.py run
~~~

## 3. Inspect the evidence

~~~bash
kubectl --context kind-suffyan-labs -n sa-blue-green-switch get service store -o yaml
kubectl --context kind-suffyan-labs -n sa-blue-green-switch get endpointslices -l kubernetes.io/service-name=store -o wide
kubectl --context kind-suffyan-labs -n sa-blue-green-switch exec buyer -- wget -qO- http://store/
~~~

The runner prints blue, green and blue in order. At the end both versions are running but the Service points back to blue. Compare EndpointSlice addresses with `get pods -o wide`.

**If the result differs.** Inspect the selected label and both readiness probes. A brief delay after changing a selector is expected. Run `python3 lab.py inspect` for workload status and recent events. Keep the failing namespace until you have captured the relevant observations.

## Design review

Existing connections can continue on the previous backend. Keep both releases compatible until old sessions have drained.

**Try a change.** Add a third release. Write a preflight check that refuses a switch when the target has no ready Pods.

## 4. Clean up

~~~bash
python3 lab.py clean
~~~

This removes the labeled `sa-blue-green-switch` namespace and its lab data. Clean before repeating. After the last project, `kind delete cluster --name suffyan-labs` removes the entire disposable cluster. Use it only when you no longer need anything on that cluster.
