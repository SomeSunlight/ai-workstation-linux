#!/usr/bin/env python3
"""Generate credential-free native Agent Configs desired state."""
import argparse
import json
import re
from urllib.parse import urlsplit


def deployment(uid, user, image, model, name="hermes", provider="openrouter", endpoint=None, deployment_name="aiw-hermes"):
    if not re.fullmatch(r"[a-z][a-z0-9-]{0,39}", deployment_name):
        raise ValueError("Invalid deployment name")
    if not re.fullmatch(r"[a-z][a-z0-9-]{0,39}", name):
        raise ValueError("Invalid sandbox name")
    if not re.fullmatch(r"[a-zA-Z0-9._:/-]+", model):
        raise ValueError("Invalid model ID")
    if provider == "openrouter":
        if endpoint is not None:
            raise ValueError("OpenRouter endpoint is fixed")
        endpoint, credential = "https://openrouter.ai/api/v1", "OPENROUTER_API_KEY"
    elif provider == "dispatcher":
        url = urlsplit(endpoint or "")
        if (url.scheme != "https" or not url.hostname or url.username is not None
                or url.password is not None or url.query or url.fragment
                or not url.path or url.path == "/" or any(c.isspace() for c in endpoint)):
            raise ValueError("Use the approved HTTPS OpenAI-compatible base URL, without credentials or query")
        if url.port is not None and not 1 <= url.port <= 65535:
            raise ValueError("Invalid Dispatcher port")
        credential = "AIW_DISPATCHER_API_KEY"
    else:
        raise ValueError("Unknown provider")
    return {
        "apiVersion": "nemoclaw.nvidia.com/v1alpha1", "kind": "NemoClawConfig",
        "metadata": {"name": deployment_name, "uid": uid},
        "spec": {
            "gateway": {"management": "managed", "target": {"podman": {
                "engine": f"unix:///run/user/{user}/podman/podman.sock", "port": 17681}}},
            "inferenceProviders": {provider: {
                "provider": "openai", "api": "openai-completions",
                "credential": {"env": credential}, "endpoint": endpoint}},
            "sandboxes": {name: {
                "image": {"ref": image}, "network": {"tier": "isolated"},
                "harness": {"kind": "nvidia.fabric.hermes",
                            "settings": {"interfaces": {"terminal": {"port": 9119}}}},
                "agent": {"name": "main", "auth": {"method": "api-key"},
                          "inference": {"routes": [{"name": "primary",
                              "providerRef": provider, "overrides": {"model": model}}]}}}}
        }
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("uid", "user", "image", "model"):
        parser.add_argument(arg)
    parser.add_argument("--name", default="hermes")
    parser.add_argument("--deployment-name", default="aiw-hermes")
    parser.add_argument("--provider", choices=("openrouter", "dispatcher"), default="openrouter")
    parser.add_argument("--endpoint")
    args = parser.parse_args()
    try:
        print(json.dumps(deployment(**vars(args)), indent=2))
    except ValueError as exc:
        parser.error(str(exc))
