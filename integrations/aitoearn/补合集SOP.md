# 发布后补合集 SOP（固化 2026-12-24，依据 003 实操）

> aitoearn 的「发布作品」弹窗里 **没有任何平台的合集字段**（抖音只有位置+自主声明、B站只有分区+类型+转载、小红书/视频号只有声明+位置、快手只有描述）。
> 所以流程固定为：**aitoearn 发完 → 用公司2 的 Chrome「大宝」profile 逐个平台后台补合集 → 核对数字 → 记台账**。
> 工具：omni_device_use 的 gcu（`gcu.listWindows('Chrome')` → `gcu.getApp('Chrome.UserData.Profile1', {windowId: 2})`）；可直接用页面里 Ctrl+L 打开 URL。

## 一、平台 → 合集 固定对照

| 平台 | 账号 | 合集 | 合集 URL / 入口 |
|---|---|---|---|
| 抖音 | 艾伦和艾薇 | 10大美女盘点 | https://creator.douyin.com/creator-micro/content/manage → 「合集管理」 |
| 快手 | 徐艾伦 Alan | 全网首发 | https://cp.kuaishou.com/article/manage/collection （合集 id 265296534） |
| 哔哩哔哩 | 徐艾伦xAlan | 全网首发 | https://member.bilibili.com/platform/upload-manager/article → 顶部「添加合集」 |
| 微信视频号 | 徐艾伦Alan | 全网首发 | https://channels.weixin.qq.com/platform/post/list → 「合集 (1)」tab |
| 小红书 | 徐艾伦 | 铅黄名片 | ❌ 网页端没有合集入口，见第五节 |

## 二、抖音（约 2 分钟）

1. 打开 https://creator.douyin.com/creator-micro/content/manage
2. 点「合集管理」→ 找到「10大美女盘点」→ 点「编辑合集」
3. 点「添加作品」→ 列表里勾选新视频（可先点「只看可添加作品」过滤）→「已选择 N → N+1」→ 点「确认」
4. 「合集内作品配置」数量 +1 → 点「保存」→ 跳回合集管理 → 核对「10大美女盘点」作品数 +1

坑：
- 该视频的「编辑作品」页**没有**合集字段，别走编辑路线。
- 列表里已在合集中的条目显示「取消选择作品」；未在的按钮是「选择作品」。

## 三、快手（约 2 分钟，**必须用 JS 点加号**）

1. 打开 https://cp.kuaishou.com/article/manage/collection → 点「全网首发」卡片进合集编辑页
   （URL 形如 `https://cp.kuaishou.com/article/publish/collection?collectionId=265296534&tubeId=265296534`）
2. 点「添加作品」→ 右侧打开抽屉（`.drawer__content`），第一条就是刚发的视频
3. ⚠️ 抽屉里那个「＋」用坐标点击无效（试过多次，只出现红框不加）。改用地址栏执行 JS（Ctrl+L → 敲入 → 回车）：

   ```js
   javascript:(()=>{let b=document.querySelector('.video-item__control__add-btn');b.click()})()
   ```

   成功后「全部作品 11 → 12」、条目变「已添加」
4. 点窗口左侧空白（如归一化坐标 `[300,300]`）关闭抽屉
5. 点底部「修改」→ 回到合集管理 → 卡片显示「包含 12 个视频」

坑：
- **抽屉没关就点「修改」可能不生效**；保存后刷新一下确认数字变了（曾出现点修改后重新加载还是 11，重做一次才成）。
- 左侧导航有「作品管理 / 合集管理」两页，别进错。

## 四、哔哩哔哩（约 1 分钟）

1. 打开 https://member.bilibili.com/platform/upload-manager/article
2. 顶部蓝色条点「添加合集」→ 展开选择面板（已选0个）
3. 勾选目标视频 checkbox → 「已选1个」→ 点「加入合集」
4. 弹窗：点「请选择合集」→ 选「全网首发」→ 点「确定」
5. 验证：https://member.bilibili.com/platform/upload-manager/ep → 点「全网首发」→ 顶部「共 N 集」+1（003 后 132 集）

坑：已在别的合集的稿件会显示「该稿件已在合集中，暂不支持加入其他合集」。

## 五、微信视频号（约 2 分钟）

1. 打开 https://channels.weixin.qq.com/platform/post/list（或首页 → 内容管理 → 视频）
2. 顶部 tab 点「合集 (1)」→ 表格里「全网首发」那行点「编辑」
3. 进合集编辑页 → 点「添加视频」→ 弹窗里「搜索视频」输入标题关键词（如「奥内拉」）→ 只剩该条 → 勾选 checkbox
4. ⚠️ 勾选后底部的「取消 / 添加(N)」在屏幕外：要在弹窗里向下滚动（`win3.scroll([500,700],'down',2)`）→ 出现「添加(1)」→ 点它
5. 「全部视频 (N)」+1 即成功（出现「已添加」）

坑：视频管理页每行的操作菜单只有 置顶/分享/弹幕管理/评论管理/修改描述和封面/可见权限/删除——**没有合集**。
左侧导航图标没有文字标签，直接走 URL `post/list` 最快。

## 六、小红书（PC 无解，目前只能手机）

- 试过 `creator.xiaohongshu.com/new/note-manager`（笔记管理）、`www.xiaohongshu.com/user/profile/<uid>` 个人主页：页面里 `document.body.innerText` 完全没有「合集」二字，没有创建/管理入口。
- `/creator/notes` 会被重定向到 `/new/home`；`/new/collection` 是 404。
- 目前只能：**手机 小红书 App → 我 → 创作中心 → 合集管理 → 铅黄名片 → 添加笔记**（或该笔记 → ⋯ → 加入合集）。
- 公司2 电脑 `adb devices` 没有设备；等找到 PC 入口或手机通道再自动化。

## 七、验证标准（每次补完必须核对）

| 平台 | 核对点 | 004 后 | 003 后 |
|---|---|---|---|
| 抖音 | 合集管理「10大美女盘点」作品数 | 40 | **41** |
| 快手 | 合集管理「全网首发」卡片「包含 N 个视频」 | 11 | **12** |
| B站 | 合集管理点进「全网首发」→「共 N 集」 | 131 | **132** |
| 视频号 | 合集编辑页「全部视频 (N)」 | 50 | **51** |
| 小红书 | App 内「铅黄名片」 | 有 004 | 待补 |

## 八、收尾

- 把各平台合集数字写进 `任务台账.md` 当天那行。
- 快手那条 JS 也可以从 `tools/kuaishou_add_btn.js` 里复制。