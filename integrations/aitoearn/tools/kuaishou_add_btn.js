// 快手合集编辑页：点抽屉里第一条作品的「＋」加号（坐标点击无效，用这段 JS）
// 用法：快手合集编辑页 → 点「添加作品」打开右侧抽屉 → Chrome 地址栏 Ctrl+L → 输入下面这一行 → 回车
javascript:(()=>{let b=document.querySelector('.video-item__control__add-btn');b.click()})()
//
// 备选（要指定第 N 条）：document.querySelectorAll('.video-item__control__add-btn')[N-1].click()
// 成功后：抽屉「全部作品」+1；点空白处关抽屉 → 点底部「修改」→ 合集管理页确认「包含 N 个视频」。