# External AI agent integrations retired

External AI agent connections, MCP access, and agent browser-pane sign-in are
disabled. Sellbird's own sales agents continue to operate through local Ollama
inference.

The dashboard remains available with its normal local sign-in. For its local
model status and configuration, open **Set up → Local AI**. To disable Ollama
cloud features, set `OLLAMA_NO_CLOUD=1` in the environment that starts the
Ollama server. See [configuration](configuration.md) for more information.
