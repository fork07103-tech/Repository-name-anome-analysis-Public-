# 链上地址集群分析 Flask Demo

一个可直接部署到 Railway 的 Flask 小项目。

项目提供：

- 首页表格展示集群结果
- `/clusters` 接口读取 `clusters.xlsx`
- `/health` 健康检查接口
- `railway.json` 生产启动配置

## 项目结构

```text
.
├── app.py
├── analysis.py
├── requirements.txt
├── railway.json
└── templates/
    └── index.html
```

## 本地运行

安装依赖：

```bash
pip install -r requirements.txt
```

生成示例数据：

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

如果你希望在 Railway 上使用持久化结果文件，可以：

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

- `clusters.xlsx` 是分析结果文件，默认已加入 `.gitignore`，不会提交到 GitHub
- 如果你希望演示仓库里直接带示例结果，可以手动移除 `.gitignore` 里的 `clusters.xlsx`
