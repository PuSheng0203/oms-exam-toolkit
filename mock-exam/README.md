# mock-exam — 本地模拟考试页

用于在不登录 OMS、不接触真实考试的情况下，自检 `auto_exam.py` 的页面交互链路。
页面 DOM 结构与真实 OMS 考试页保持一致（`data-e2e="problemAnswerOptions"`、`input-radio-option-<题号>-<选项>`、判断题 `-TRUE/-FALSE`），题目和判分全部是虚构的。

## 文件

| 文件 | 作用 |
| --- | --- |
| `index.html` | 模拟题目页骨架（工具栏、题目区、结果面板） |
| `app.js` | 渲染题目、选项状态、保存、下一题、自动切题、限速与重复提交保护 |
| `questions.json` | 8 道固定虚构题（单选 / 多选 / 判断 `TRUE/FALSE` / 判断 `T/F`） |
| `mock_ai.py` | 单进程同时提供静态页面与 `/v1/chat/completions`，按题库返回固定答案 |
| `mock_config.json` | `auto_exam.py` 用的配置：指向 `http://127.0.0.1:18010/v1` |
| `verify_result.py` | 通过 CDP 读取页面状态，打印作答/标准答案/得分 |
| `run_mock_test.bat` | 一键自检：启动 mock 服务 → 启动浏览器 → 跑自动答题 → 校验 → 清理 |

## 一键自检

```bat
run_mock_test.bat
```

脚本会：

1. 清理上一轮残留的 mock 浏览器与 mock 服务；
2. 启动 `mock_ai.py --port 18010`；
3. 用 Edge/Chrome 打开 `http://127.0.0.1:18010/index.html`，带 `--remote-debugging-port=9333` 和独立用户目录 `%TEMP%\oms-mock-profile`；
4. 运行 `..\auto_exam.py --config mock_config.json --next --submit --max-questions 8`；
5. 运行 `verify_result.py`，打印得分与逐题结果；
6. 按任意键后关闭 mock 浏览器与 mock 服务。

预期输出结尾：

```text
[verify] 已作答 8/8，已保存 8/8，已交卷=True
[verify] 得分：8 / 8
[mock] 结果：全部正确，自动答题链路通过。
```

## 场景

```bat
run_mock_test.bat multi      :: 一页多题（每页 4 题）
run_mock_test.bat autosave   :: 保存后自动切题
run_mock_test.bat autoopt    :: 点选选项后自动切题
run_mock_test.bat ratelimit  :: 首次保存触发“您访问得太快”
run_mock_test.bat wrong      :: mock AI 故意答错，验证判分
```

| 场景 | 预期现象 |
| --- | --- |
| 默认 | 每题点选项 → 保存 → 下一题，最后交卷，得分 8/8 |
| `multi` | 每页 4 题一次处理完，只点一次保存和下一题，得分 8/8 |
| `autosave` | 保存后页面自动翻页，日志出现“保存后页面已自动切到下一题，不再点下一题” |
| `autoopt` | 点选项后页面自动翻页，日志出现“页面已自动切到下一题” |
| `ratelimit` | 首次保存被拒，日志出现“检测到页面限速/重复提交提示，等待 10 秒”，之后恢复，得分 8/8 |
| `wrong` | 全部答错，得分 0/8，`verify_result.py` 退出码为 1 |

## 手动运行

```bat
cd mock-exam
python mock_ai.py --port 18010
```

另开一个窗口：

```bat
"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe" ^
  --remote-debugging-port=9333 --user-data-dir="%TEMP%\oms-mock-profile" ^
  "http://127.0.0.1:18010/index.html?layout=multi"

python ..\auto_exam.py --config mock_config.json --next --submit --max-questions 8
python verify_result.py --port 9333 --prefer 127.0.0.1:18010
```

`mock_ai.py` 其他参数：

- `--mode correct|wrong`：返回题库标准答案 / 故意返回错误答案；
- `--delay 0.5`：模拟模型响应延迟；
- `--bank other.json`：换一份同格式题库。

## 页面参数

| 参数 | 取值 | 说明 |
| --- | --- | --- |
| `layout` | `single` / `multi` | 单题单页 / 一页多题 |
| `perpage` | 数字，默认 4 | `multi` 模式每页题数 |
| `autoswitch` | `off` / `save` / `option` | 关闭 / 保存后切题 / 选完选项后切题 |
| `ratelimit` | `1` | 首次保存提示“您访问得太快，请稍后再试”，8 秒内保存被拒 |
| `repeatguard` | `0` | 关闭“不可提交与上次提交完全一样的答案”保护（默认开启） |

页面右上角的“自动切题”开关可在 `off` 与 `save` 之间切换；“重置”按钮重新加载当前页面。

## 页面 DOM 对照

```html
<section class="question" id="q1">
  <div class="q-head">第 1 题 / 单选题 / 2 分</div>
  <div class="q-stem">题干……</div>
  <div class="q-options" data-e2e="problemAnswerOptions">
    <label class="option" for="input-radio-option-q1-A">
      <input type="radio" id="input-radio-option-q1-A" name="q1" value="A">
      <span class="opt-key">A</span><span class="opt-text">选项内容</span>
    </label>
    ...
  </div>
</section>
```

- 输入框的 `name` 等于题目容器 `id`，`extract.js` 据此按题分组，支持一页多题；
- 选项 `id` 以选项键结尾：`-A`、`-B`、`-C`、`-D`、`-TRUE`、`-FALSE`、`-T`、`-F`；
- 输入框保持可见（`visible()` 要求宽高大于 0、`opacity` 不为 0），点击走真实鼠标事件。

## verify_result.py 退出码

| 退出码 | 含义 |
| --- | --- |
| 0 | 已交卷且全部正确 |
| 1 | 未交卷，或存在错题 / 未作答 |
| 2 | 没连上 mock 页面（页面未加载或连到了别的标签页） |

## 能验证 / 不能验证

能验证：题目与选项提取、单选 / 多选 / 判断（`T/F`、`TRUE/FALSE`）、点击、保存、下一题、自动切题识别、一页多题、限速等待、重复提交保护、交卷、API 配置与 JSON 解析、日志输出。

不能验证：OMSClient 扫码登录、账号权限、服务端提交与判分、真实考试页面的版本差异与 DOM 变化、监考端状态、摄像头与屏幕共享、AI 答案本身的正确性。

## 常见问题

**Q: 页面显示“题库加载失败”？**
A: 不要直接双击 `index.html`（`file://` 下无法 `fetch`）。先运行 `python mock_ai.py --port 18010`，再访问 `http://127.0.0.1:18010/index.html`。

**Q: 浏览器调试端口 9333 被占用？**
A: 关闭之前残留的 mock 浏览器，或直接重跑 `run_mock_test.bat`（会自动清理带 `oms-mock-profile` 的浏览器进程）。

**Q: 自动答题脚本卡在“请先保存”/不翻页？**
A: mock 页要求“保存”成功后才能翻页；限速或重复提交被拒时也会阻止翻页。查看页面底部提示与脚本日志，确认是否触发了 `ratelimit` 或重复提交保护。
