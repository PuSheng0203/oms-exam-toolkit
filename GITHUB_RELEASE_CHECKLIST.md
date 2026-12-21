# GitHub 发布操作清单

## 0. 已确认的发布配置

- GitHub 用户名：`PuSheng0203`
- 仓库名：`oms-exam-toolkit`
- 版权持有人：`PuSheng`
- 联系邮箱：暂不公开（用 GitHub 私信 @PuSheng0203 或 Security Advisory）
- 许可证：MIT
- 版本号：`0.1.0`
- 不保留：`WORKBUDDY_PROMPT.txt`、`answer_plugin.js`、`publish_to_github.py`（已从仓库移除）
- 会把 `oms-bypass-release.zip` 作为首个 Release 的附件
- 支持范围：OMSClient v2.1.3 / Windows 10/11 x64
- 不添加 GitHub Actions/CI（当前项目没有 CI，不应虚构）

## 1. 发布前本地准备

```powershell
cd C:\Users\Pusheng\Documents\deepseek-harness\default-workspace\oms-bypass-release
```

1. 确认 `LICENSE` 中的 `PuSheng`、`README.md` 中的 `PuSheng` 已替换。
2. 确认没有敏感文件被 `git add`：
   ```powershell
   Get-ChildItem -Force
   # 不应出现：config.json（有真实 Key）、logs/、watch/、python_exe.txt、omslauncher.exe、*.dmp
   ```
3. 本地自检：
   ```powershell
   python -m py_compile oms_bypass.py oms_cdp.py auto_exam.py watch_dump.py inject_stealth.py test_ai.py
   omslauncher.exe oms_bypass.py --test
   ```
   `--test` 应输出 `PARSER TEST OK`；`test_ai.bat` 应输出 `AI OK: OK`（测试时使用不提交的 `config.json`）。

## 2. 初始化 Git 仓库

```powershell
git init -b main
git add .
git status --short
# 确认输出中没有 config.json、logs、watch、*.log、*.dmp、python_exe.txt、omslauncher.exe
git commit -m "chore: initial open-source release v0.1.0"
```

> 注意：`config.json` 必须被 `.gitignore` 忽略。若此前已经 `git add` 过，执行 `git rm --cached config.json`。

## 3. 创建远程仓库并推送

在 GitHub 网页选择 **New repository**，仓库名 `oms-exam-toolkit`，Public，**不要**勾选初始化 README/.gitignore/LICENSE。然后执行：

```powershell
git remote add origin https://github.com/PuSheng0203/oms-exam-toolkit.git
git branch -M main
git push -u origin main
```

或者使用 GitHub CLI：

```powershell
gh auth login
gh repo create PuSheng0203/oms-exam-toolkit --public --source=. --remote=origin --push
```

## 4. 设置仓库描述与主题

网页 Settings 中填写，或用 `gh`：

```powershell
gh repo edit PuSheng0203/oms-exam-toolkit `
  --description "OMS 考试客户端本地研究与自动化测试工具（Frida + QtWebEngine CDP）" `
  --add-topic oms `
  --add-topic frida `
  --add-topic qtwebengine `
  --add-topic automation `
  --add-topic exam-tool
```

建议在 Settings 中开启 Issues、关闭 Wiki（如果没有维护计划），并在 SECURITY 中选择 Private vulnerability reporting。

## 5. 创建首个 Release

```powershell
git tag -a v0.1.0 -m "v0.1.0"
git push origin v0.1.0

gh release create v0.1.0 oms-bypass-release.zip --title "v0.1.0" --notes-file CHANGELOG.md
```

或者网页：Releases → Draft a new release → Tag `v0.1.0` → 粘贴 `CHANGELOG.md` 的 `[0.1.0]` 内容。

## 6. 发布前检查清单

- [x] LICENSE 版权持有人：PuSheng（2026）
- [x] README 已确认
- [ ] `config.json` 不在仓库（`git status`/`git ls-files` 检查）
- [ ] 没有 `logs/`、`watch/`、`*.log`、`*.dmp`、`python_exe.txt`、`omslauncher.exe`
- [ ] 没有真实 API Key（搜索 `ark-`、`sk-`、`api_key`）
- [ ] 没有考生姓名/考号等个人信息
- [ ] `config.example.json` / `config.ark.example.json` 只有占位符
- [ ] `python -m py_compile` 全部通过
- [ ] `oms_bypass.py --test` 输出 `PARSER TEST OK`
- [ ] `test_ai.bat` 在干净机器上验证成功
- [ ] `setup.bat` 在干净 Windows VM 测试过（装依赖、生成 omslauncher.exe）
- [ ] README 的目录结构/文件名与实际一致
- [ ] CHANGELOG 版本号、tag、Release 标题一致
- [ ] 仓库 description、topics、About 已填写
- [ ] Issues / Security advisory 设置已确认
- [x] 已确认不保留 WORKBUDDY_PROMPT.txt / answer_plugin.js / publish_to_github.py（已移除）
- [x] 已确认附带 oms-bypass-release.zip 作为 Release 附件
