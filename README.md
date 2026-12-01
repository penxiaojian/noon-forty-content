# 午间四十分 · 每日内容

行测政治理论每天一份的备考内容。由 GitHub Actions 每天北京时间 10:30 自动生成，不依赖任何一台电脑开着。

## App 怎么拿到内容

App 启动时依次尝试：

1. `https://raw.githubusercontent.com/penxiaojian/noon-forty-content/main/content.json`
2. 同站 `content.json`
3. 页面里内联的快照（最近 7 天）

任一条拿到就用，所以云端断更时 App 仍能打开，只是内容停在最近一份。

## 每天发生什么

1. Actions 按 `30 2 * * *`（UTC）触发，即北京时间 10:30。
2. `generate.py` 读 `plan.py` 的考点池，选一个 40 天内没做过的考点。
3. 按「篇」定位到十五五纲要的对应章节（或按关键词检索其他文件），取 8 段原文。
4. 调 DeepSeek，要求只能从这 8 段里逐字摘句。
5. 程序逐字核对：`sz.f`、`sc.gold`、`ll.key` 必须能在语料里找到连续原文，对不上就带着错误重来，最多三次。
6. 通过后写入 `content.json` 与 `data/plan.json`，提交回仓库。

## 目录

| 路径 | 作用 |
|---|---|
| `corpus/` | 原文语料。十五五纲要、十五五建议、二十大报告、四中全会公报、三中全会公报、历史决议 |
| `generate.py` | 生成与校验 |
| `plan.py` | 47 项考点池，40 天不重复，记录写在 `data/plan.json` |
| `content.json` | 内容库，App 读的就是它 |
| `.github/workflows/daily.yml` | 定时任务 |

## 手动跑一次

```bash
DEEPSEEK_API_KEY=sk-xxx python generate.py            # 今天还没有就生成
DEEPSEEK_API_KEY=sk-xxx python generate.py --force    # 覆盖今天
DEEPSEEK_API_KEY=sk-xxx python generate.py --date 2026-12-02
DEEPSEEK_API_KEY=sk-xxx python generate.py --pick A7  # 指定考点
python generate.py --dry                              # 只看选中哪些段落，不调模型
```

## 校验没过怎么办

日志里会写具体哪句对不上，例如「sz[1].f 不是原文原句」。常见原因是模型改了一个字或把两句拼起来。脚本会自动重试，三次都不过当天就不写，Actions 标红。这时看一眼候选考点是不是语料不足（比如马原类，语料里没有对应章节），换一个考点即可。

## 补语料

```bash
python fetch_corpus.py           # 重抓 SRC 列表里的三篇
```

或者直接往 `corpus/` 放 txt：一段一行，文件按编号命名。新增文件后，`generate.py` 会自动纳入检索。

## 考点池

`plan.py` 里 47 项，分五档：十五五各领域 18、创新理论与会议 11、马原 7、党史外交 6、专项 5。想看今天该做什么：

```bash
python plan.py
```

走完一轮后同名考点可以再做，但必须换原文段落、换设问、换辨析对象。

## 密钥

`DEEPSEEK_API_KEY` 存在仓库的 Actions secrets 里，代码和 content.json 都不含密钥。
