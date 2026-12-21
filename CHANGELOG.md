# Changelog

所有重要变更记录在此文件。格式参考 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/)，版本号遵循 [Semantic Versioning](https://semver.org/lang/zh-CN/)。

## [Unreleased]

## [0.2.0] - 2026-12-21

### Added
- `mock-exam/` 本地 mock 考试页与固定答案服务：`run_mock_test.bat` 一键自检、`verify_result.py` 校验得分
- `auto_exam.py --max-questions N`：答完 N 道题后退出，便于 mock 自检

### Changed
- `.gitignore` 仅忽略仓库根目录的 `mock_ai.py` / `test_config.json`，不再误忽略 `mock-exam/mock_ai.py`

## [0.1.0] - 2026-12-21

### Added
- `setup.bat` 便携初始化脚本
- `config.ark.example.json` 火山方舟配置示例
- `double_check` 二次复核选项
- `oms_bypass.py` 自动检测 OMSClient 路径（环境变量/注册表/常见目录）
- 服务端关闭命令日志 `[WS-RECV] SERVER CLOSE cmd=6`
- `auto_exam.py` 支持一页多题、判断题 T/F 与 TRUE/FALSE、自动切题检测
- 遇到限速/重复提交提示自动等待 10 秒
- 未应答时不再重复提交相同答案
- Frida Hook 改写 OMSClient 监控上报
- QtWebEngine DevTools 端口与 CDP 工具
- 自动答题循环（单选/多选/判断）
- 页面快照与日志
