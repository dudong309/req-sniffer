#!/bin/bash
# 需求嗅探系统 - 一键创建所有文件
# 在本地终端执行此脚本，会自动创建完整项目结构

TARGET_DIR="$HOME/req-sniffer"
echo "将在 $TARGET_DIR 创建项目文件..."
mkdir -p "$TARGET_DIR"
cd "$TARGET_DIR"

# 创建目录结构
mkdir -p server/admin server/file_store server/llm server/parsers server/data/uploads
mkdir -p server/test
mkdir -p extension/background extension/content_scripts extension/popup extension/icons
mkdir -p extension/lib/singlefile
mkdir -p docs scripts

echo "目录结构创建完成，请继续执行以下操作："
echo "1. 复制各文件内容到对应路径"
echo "2. 或运行: code .  在 VS Code 中打开项目"
echo ""
echo "项目路径: $TARGET_DIR"
