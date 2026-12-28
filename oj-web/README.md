# Microservice OJ Web

新版前端独立运行。先按仓库根目录的 README 启动现有服务，确保 API 在 `http://localhost:8000` 可用，再在本目录运行以下命令。

```sh
npm ci
npm run dev
```

打开 Vite 打印的地址，默认是 `http://localhost:5173`。Vite 把 `/api` 请求转发给现有 API。旧版入口和后台仍可通过 `http://localhost:8000` 使用。

首批包含游客题库和题面、登录注册弹窗、受保护的提交入口和提交记录。新版与旧版使用不同端口，登录状态分别保存在各自的浏览器源中。

```sh
npm run lint
npm run format
npm run build
```

构建产物在 `dist/`。生产托管需要将 `/api` 转发到 FastAPI，并将前端页面路由回退到 `index.html`。
