#!/usr/bin/env python3
"""Generate credential-free native Agent Configs desired state."""
import json,sys
uid,user,image,model=sys.argv[1:]
# JSON is YAML 1.2 compatible; no runtime credentials in desired state.
print(json.dumps({"apiVersion":"nemoclaw.nvidia.com/v1alpha1","kind":"NemoClawConfig",
 "metadata":{"name":"aiw-hermes","uid":uid},"spec":{
 "gateway":{"management":"managed","target":{"podman":{"engine":f"unix:///run/user/{user}/podman/podman.sock","port":17681}}},
 "inferenceProviders":{"openrouter":{"provider":"openai","api":"openai-completions","credential":{"env":"OPENROUTER_API_KEY"},"endpoint":"https://openrouter.ai/api/v1"}},
 "sandboxes":{"hermes":{"image":{"ref":image},"network":{"tier":"isolated"},
 "harness":{"kind":"nvidia.fabric.hermes","settings":{"interfaces":{"terminal":{"port":9119}}}},
 "agent":{"name":"main","auth":{"method":"api-key"},"inference":{"routes":[{"name":"primary","providerRef":"openrouter","overrides":{"model":model}}]}}}}}},indent=2))
