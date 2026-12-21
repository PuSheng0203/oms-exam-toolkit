# Changelog

所有重要变更记录在此文件。格式参考 [Keep a Changelog](https://keepachangelog.com/zh-CN/1.1.0/)，版本号遵循 [Semantic Versioning](https://semver.org/lang/zh-CN/)。

## [Unreleased]

### Added
- `setup.bat` 便携初始化脚本
- `config.ark.example.json` 火山方舟配置示例
- `double_check` 二次复核选项
- `oms_bypass.py` 自动检测 OMSClient 路径（环境变量/注册表/常见目录）
- 服务端关闭命令日志 `[WS-RECV] SERVER CLOSE cmd=6`

### Changed
- `auto_exam.py` 支持一页多题、判断题 T/F 与 TRUE/FALSE、自动切题检测
- 遇到限速/重复提交提示自动等待 10 秒
- 未应答时不再重复提交相同答案

## [0.1.0] - 2026-12-21

### Added
- Frida Hook 改写 OMSClient 监控上报
- QtWebEngine DevTools 端口与 CDP 工具
- 自动答题循环（单选/多选/判断）
- 页面快照与日志
