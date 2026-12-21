# 贡献指南

欢迎提交 Issue 或 Pull Request。请先确保你的使用与贡献行为符合所在机构的规定。

## 开发环境

1. Windows 10/11 x64，Python 3.12。
2. 安装依赖：
   ```bat
   python -m pip install -i https://pypi.tuna.tsinghua.edu.cn/simple frida psutil websocket-client
   ```
3. 本地有 OMSClient 才能做完整联调；没有时至少保证 `python -m py_compile` 通过。

## 提交 Issue

- 说明操作系统、Python 版本、OMSClient 版本。
- 附上**脱敏后的** `oms_bypass.log` 和 `logs\auto_exam.log` 片段。
- **不要**粘贴 API Key、`config.json` 原文、考生姓名/考号、页面快照。
- 描述复现步骤和期望/实际结果。

## 提交 Pull Request

1. Fork 仓库并创建分支：
   ```bash
   git checkout -b fix/some-bug
   ```
2. 修改后自检：
   ```bat
   python -m py_compile oms_bypass.py oms_cdp.py auto_exam.py watch_dump.py inject_stealth.py test_ai.py
   omslauncher.exe oms_bypass.py --test
   ```
3. 确认没有提交敏感文件：`config.json`、`logs/`、`watch/`、`*.log`、`__pycache__/`、`*.dmp`。
4. 在 PR 中说明改动内容、影响范围、测试方式。

## 代码风格

- Python 保持 3.12 可运行，不引入未在 `setup.bat` 中声明的依赖（新增依赖请同步更新 `setup.bat` 和 `INSTALL.md`）。
- 前端 JS（`extract.js`、`stealth.js`、`oms_hook.js`）避免使用仅新版 Chromium 支持的语法，需兼容 Qt6 WebEngine。
- 不要提交任何真实 API Key 或个人信息。
