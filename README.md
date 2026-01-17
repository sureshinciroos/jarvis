# Jarvis MCP Server

Multi-agent orchestration system for Claude Code.

## Quick Start

```bash
# Run setup script
./setup.sh

# Edit configuration
nano .env

# Test installation
python3 server.py --test
python3 server.py --health-check
```

## Configuration

1. **Edit `.env` file** with your credentials:
   - `GITHUB_TOKEN`: Your GitHub personal access token
   - `GITHUB_REPO_OWNER`: Your GitHub username/org
   - `GITHUB_REPO_NAME`: Your repository name
   - `API_DOCS_REPO`: Path to your API documentation repository

2. **Add to Claude Code MCP settings**:
   ```json
   {
     "mcpServers": {
       "jarvis": {
         "command": "/home/suresh/.claude/mcp-servers/jarvis/venv/bin/python",
         "args": ["/home/suresh/.claude/mcp-servers/jarvis/server.py"]
       }
     }
   }
   ```

3. **Restart Claude Code**

## Available Tools

- `jarvis_orchestrate` - Main orchestration endpoint
- `jarvis_get_api_contract` - Direct API contract lookup
- `jarvis_create_github_issue` - Create GitHub issue
- `jarvis_list_agents` - List all agents and their status

## Documentation

See `/home/suresh/projects/trinetra/observer/JARVIS_MCP_GUIDE.md` for full documentation.

## Directory Structure

```
jarvis/
├── server.py              # Main MCP server
├── orchestrator.py        # Agent orchestrator
├── agents/                # Agent modules
│   ├── base_agent.py
│   ├── api_contract/
│   └── github/
├── config.yaml            # Configuration file
├── .env                   # Environment variables
├── requirements.txt       # Python dependencies
├── setup.sh               # Setup script
├── logs/                  # Log files
└── README.md              # This file
```

## Troubleshooting

### Health Check
```bash
python3 server.py --health-check
```

### Test Mode
```bash
python3 server.py --test
```

### View Logs
```bash
tail -f logs/jarvis.log
```

## Support

For issues and questions, see the main documentation at:
`/home/suresh/projects/trinetra/observer/JARVIS_MCP_GUIDE.md`
