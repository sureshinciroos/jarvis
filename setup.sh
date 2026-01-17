#!/bin/bash

# Jarvis MCP Server Setup Script

set -e

echo "🤖 Jarvis MCP Server Setup"
echo "=========================="
echo ""

# Colors for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Get the directory where this script is located
SCRIPT_DIR="$( cd "$( dirname "${BASH_SOURCE[0]}" )" && pwd )"
cd "$SCRIPT_DIR"

echo "📁 Working directory: $SCRIPT_DIR"
echo ""

# Check Python version
echo "🐍 Checking Python version..."
if ! command -v python3 &> /dev/null; then
    echo -e "${RED}✗ Python 3 not found. Please install Python 3.9 or higher.${NC}"
    exit 1
fi

PYTHON_VERSION=$(python3 --version | cut -d' ' -f2)
echo -e "${GREEN}✓ Python $PYTHON_VERSION found${NC}"
echo ""

# Create virtual environment
echo "📦 Creating virtual environment..."
if [ -d "venv" ]; then
    echo -e "${YELLOW}! Virtual environment already exists, skipping...${NC}"
else
    python3 -m venv venv
    echo -e "${GREEN}✓ Virtual environment created${NC}"
fi
echo ""

# Activate virtual environment
echo "🔌 Activating virtual environment..."
source venv/bin/activate
echo -e "${GREEN}✓ Virtual environment activated${NC}"
echo ""

# Upgrade pip
echo "⬆️  Upgrading pip..."
pip install --upgrade pip --quiet
echo -e "${GREEN}✓ pip upgraded${NC}"
echo ""

# Install dependencies
echo "📚 Installing dependencies..."
pip install -r requirements.txt --quiet
echo -e "${GREEN}✓ Dependencies installed${NC}"
echo ""

# Create .env file if it doesn't exist
echo "⚙️  Configuring environment..."
if [ ! -f ".env" ]; then
    echo "Creating .env file from template..."
    cp .env.template .env
    echo -e "${YELLOW}! Please edit .env file with your configuration${NC}"
    echo -e "${YELLOW}! Required: GITHUB_TOKEN, GITHUB_REPO_OWNER, GITHUB_REPO_NAME, API_DOCS_REPO${NC}"
else
    echo -e "${GREEN}✓ .env file already exists${NC}"
fi
echo ""

# Create logs directory
echo "📝 Creating logs directory..."
mkdir -p logs
echo -e "${GREEN}✓ Logs directory created${NC}"
echo ""

# Test installation
echo "🧪 Testing installation..."
python3 server.py --test
echo ""

# Health check
echo "🏥 Running health check..."
python3 server.py --health-check
echo ""

echo "✅ Setup completed!"
echo ""
echo "Next steps:"
echo "1. Edit .env file with your configuration:"
echo "   nano .env"
echo ""
echo "2. Add Jarvis to your Claude Code MCP settings:"
echo "   {\"
echo "     \"mcpServers\": {"
echo "       \"jarvis\": {"
echo "         \"command\": \"$SCRIPT_DIR/venv/bin/python\","
echo "         \"args\": [\"$SCRIPT_DIR/server.py\"]"
echo "       }"
echo "     }"
echo "   }"
echo ""
echo "3. Restart Claude Code"
echo ""
echo "4. Test Jarvis in Claude Code:"
echo "   'List available Jarvis agents'"
echo ""
echo "📖 Documentation: $SCRIPT_DIR/../../JARVIS_MCP_GUIDE.md"
echo ""
