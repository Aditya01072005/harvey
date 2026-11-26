# Codex inference retired

Sellbird no longer supports Claude, Codex, hosted model APIs, or CLI-based
inference. The only supported inference runtime is the local Ollama server at
`http://127.0.0.1:11434`; the default model is `qwen3:4b`.

Configure the local model in `sellbird.yaml`:

```yaml
brain:
  provider: ollama
  model: qwen3:4b
  timeout_seconds: 120
```

Sellbird does not fall back to another provider when Ollama is unavailable.
Pending work stays pending until Ollama is available again. To disable Ollama
cloud features, set `OLLAMA_NO_CLOUD=1` in the environment that starts the
Ollama server. See [configuration](configuration.md) for the current settings.
