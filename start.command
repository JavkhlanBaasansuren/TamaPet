#!/bin/bash
# macOS: Finder дээр давхар дарж ажиллуулна (эхний удаа: chmod +x start.command)
cd "$(dirname "$0")" && nohup python3 tamapet.py >/dev/null 2>&1 &
