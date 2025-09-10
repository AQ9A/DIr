#!/bin/bash

echo "Installing Directory/File Discovery Tool..."

# Install Python packages
pip3 install -r requirements.txt

# Install tools
sudo apt install -y gobuster dirb ffuf

# Make scripts executable
chmod +x start.sh clean.sh

echo "✅ Installation completed!"
echo "Run './start.sh' to start"