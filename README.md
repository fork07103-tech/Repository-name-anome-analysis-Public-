# 网格交易特征分析 Flask Demo

一个可直接部署到 Railway 的 Flask 小项目，用于读取链上交易 Excel，识别具备网格交易特征的多个地址，并在网页中展示分析结果。

项目提供：

- 首页展示网格交易分析看板
- `/analysis-results` 接口返回核心候选地址、路由聚类和证据样例
- `/clusters` 接口读取原始 `clusters.xlsx` 交易明细
- 当 `clusters.xlsx` 缺失时，`/clusters` 自动回退到仓库内示例数据
- `/health` 健康检查接口
- `railway.json` 生产启动配置

## 项目结构

```text
.
├── app.py
├── analysis.py
├── clusters.xlsx
├── demo_clusters.csv
├── requirements.txt
├── railway.json
├── outputs/                # 运行 analysis.py 后生成
└── templates/
    └── index.html
```

## 本地运行

安装依赖：

```bash
pip install -r requirements.txt
```

运行分析并生成结果文件：

```bash
python analysis.py
```

启动项目：

```bash
python app.py
```

浏览器打开：

```text
http://127.0.0.1:5000
```

如果 5000 端口被占用，可以换一个端口启动：

```bash
PORT=5001 python app.py
```

## Railway 部署

项目已经包含 Railway 配置文件 `railway.json`，启动命令为：

```bash
gunicorn app:app --bind 0.0.0.0:$PORT
```

推荐部署方式：

1. 将本目录推送到 GitHub
2. 在 Railway 中选择 `Deploy from GitHub repo`
3. 等待构建完成
4. 在 `Settings -> Networking` 里点击 `Generate Domain`

当前仓库已包含真实的 `clusters.xlsx` 输入文件，所以 Railway 从 GitHub 部署后即可直接展示分析结果。

如果你后续希望在 Railway 上改成持久化数据文件，可以：

1. 给服务挂载一个 Volume，比如挂到 `/data`
2. 在服务变量里添加 `CLUSTERS_FILE=/data/clusters.xlsx`
3. 之后让分析脚本或其他任务把结果写入这个路径

## GitHub 推送

如果这是一个新的 GitHub 仓库，可以在本地执行：

```bash
git remote add origin <your-github-repo-url>
git push -u origin main
```

## 说明

- `clusters.xlsx` 是当前分析使用的真实输入文件，已随仓库提交，方便 Railway 直接部署
- `outputs/` 下的 Excel 和 Markdown 是运行 `analysis.py` 后生成的分析产物，默认不提交
