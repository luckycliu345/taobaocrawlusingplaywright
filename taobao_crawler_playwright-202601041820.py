"""
淘宝商品详情爬虫 - Playwright版本
=====================================

功能:
1. 访问商家页面
2. 自动点击商品链接
3. 提取商品详情页数据
4. 模拟人类行为，避开反爬虫检测

使用方法:
python taobao_crawler_playwright.py --shop-url <商家页面URL>

作者: AI Assistant
日期: 2026-01-03
"""

import asyncio
import json
import time
import random
import argparse
import os
from datetime import datetime
from playwright.async_api import async_playwright
from typing import Dict, List, Optional


class TaobaoCrawler:
    """淘宝商品详情爬虫"""

    def __init__(self, headless: bool = False, connect_existing: bool = False, debug_port: int = 9222):
        """
        初始化爬虫

        Args:
            headless: 是否使用无头模式（默认False，显示浏览器）
            connect_existing: 是否连接已存在的Chrome浏览器（默认False）
            debug_port: Chrome调试端口（默认9222）
        """
        self.headless = headless
        self.connect_existing = connect_existing
        self.debug_port = debug_port
        self.browser = None
        self.context = None
        self.page = None
        self.extracted_data = {}
        self.shop_page = None  # 保存商家页面引用

        # 反爬虫检测计数器
        self.request_count = 0
        self.error_count = 0
        self.warning_count = 0
        self.detection_signs = []  # 记录可能的反爬虫检测迹象

        # 调试目录
        self.debug_dir = None
        self.current_item_debug_dir = None

    def _create_debug_dir(self, shop_url: str = None):
        """创建调试目录"""
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        self.debug_dir = os.path.join('debug_' + timestamp)

        if not os.path.exists(self.debug_dir):
            os.makedirs(self.debug_dir)
            print(f"✓ 创建调试目录: {self.debug_dir}")

        # 保存元数据
        metadata = {
            'timestamp': timestamp,
            'start_time': datetime.now().isoformat(),
            'shop_url': shop_url,
            'headless': self.headless,
            'connect_existing': self.connect_existing,
            'debug_port': self.debug_port
        }

        metadata_file = os.path.join(self.debug_dir, 'metadata.json')
        with open(metadata_file, 'w', encoding='utf-8') as f:
            json.dump(metadata, f, ensure_ascii=False, indent=2)

        print(f"✓ 元数据已保存: {metadata_file}")

    def _save_debug_file(self, filename: str, content: str, description: str = ""):
        """保存调试文件"""
        if not self.debug_dir:
            return

        filepath = os.path.join(self.debug_dir, filename)
        try:
            with open(filepath, 'w', encoding='utf-8') as f:
                f.write(content)
            print(f"✓ [保存] {description}: {filename}")
        except Exception as e:
            print(f"⚠️ 保存失败 ({filename}): {e}")

    def _save_debug_json(self, filename: str, data: dict, description: str = ""):
        """保存调试JSON文件"""
        if not self.debug_dir:
            return

        filepath = os.path.join(self.debug_dir, filename)
        try:
            with open(filepath, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            print(f"✓ [保存] {description}: {filename}")
        except Exception as e:
            print(f"⚠️ 保存失败 ({filename}): {e}")

    async def _create_item_debug_dir(self, item_index: int, product_url: str):
        """为单个商品创建调试目录"""
        timestamp = datetime.now().strftime('%H%M%S')
        self.current_item_debug_dir = os.path.join(self.debug_dir, f'item_{item_index}_{timestamp}')

        if not os.path.exists(self.current_item_debug_dir):
            os.makedirs(self.current_item_debug_dir)

        # 保存商品元数据
        item_metadata = {
            'item_index': item_index,
            'product_url': product_url,
            'timestamp': timestamp
        }

        metadata_file = os.path.join(self.current_item_debug_dir, 'metadata.json')
        with open(metadata_file, 'w', encoding='utf-8') as f:
            json.dump(item_metadata, f, ensure_ascii=False, indent=2)

        print(f"✓ 创建商品调试目录: {self.current_item_debug_dir}")

    async def _save_page_html(self, filename: str = 'page.html'):
        """保存当前页面HTML"""
        if not self.current_item_debug_dir:
            return

        try:
            html = await self.page.content()
            filepath = os.path.join(self.current_item_debug_dir, filename)
            with open(filepath, 'w', encoding='utf-8') as f:
                f.write(html)
            print(f"✓ [保存] 页面HTML: {filename}")
        except Exception as e:
            print(f"⚠️ 保存页面HTML失败: {e}")

    async def _save_page_screenshot(self, filename: str = 'screenshot.png'):
        """保存页面截图"""
        if not self.current_item_debug_dir:
            return

        try:
            filepath = os.path.join(self.current_item_debug_dir, filename)
            await self.page.screenshot(path=filepath, full_page=True)
            print(f"✓ [保存] 页面截图: {filename}")
        except Exception as e:
            print(f"⚠️ 保存页面截图失败: {e}")

    async def start(self):
        """启动或连接浏览器"""
        print("🚀 正在启动浏览器...")

        self.playwright = await async_playwright().start()

        # 判断是连接已有浏览器还是启动新浏览器
        if self.connect_existing:
            print(f"🔌 尝试连接已存在的Chrome（端口 {self.debug_port}）...")

            try:
                # 连接到已存在的Chrome
                self.browser = await self.playwright.chromium.connect_over_cdp(
                    f"http://localhost:{self.debug_port}",
                    timeout=10000  # 连接超时10秒
                )

                print("✓ 成功连接到Chrome")

                # 使用第一个上下文和页面
                contexts = self.browser.contexts
                print(f"✓ 找到 {len(contexts)} 个浏览器上下文")

                if contexts:
                    self.context = contexts[0]
                    pages = self.context.pages
                    print(f"✓ 上下文中有 {len(pages)} 个页面")

                    if pages:
                        self.page = pages[0]
                        print(f"✓ 使用第一个页面")
                        print(f"✓ 当前页面URL: {self.page.url}")
                    else:
                        print("⚠️ 没有打开的页面，创建新页面...")
                        self.page = await self.context.new_page()
                else:
                    print("⚠️ 没有浏览器上下文，创建新的...")
                    self.context = await self.browser.new_context()
                    self.page = await self.context.new_page()

                print("✓ 浏览器连接成功")

            except Exception as e:
                print(f"❌ 连接已存在的Chrome失败: {e}")
                print(f"\n{'='*80}")
                print("故障排查:")
                print(f"{'='*80}")
                print("1. Chrome是否用调试端口启动？")
                print(f"   检查命令: tasklist | findstr chrome")
                print(f"   应该看到: chrome.exe --remote-debugging-port=9222")
                print()
                print("2. 端口是否正确？")
                print(f"   检查命令: netstat -ano | findstr 9222")
                print(f"   应该看到: TCP 0.0.0.0:9222 ... LISTENING")
                print()
                print("3. 防火墙是否阻止？")
                print(f"   请确保允许 localhost:9222")
                print()
                print(f"{'='*80}")
                print("\n💡 提示: 请用以下方式启动Chrome:")
                print(f'   chrome.exe --remote-debugging-port=9222 --user-data-dir="%USERPROFILE%\\ChromeDebugData"')
                print(f"\n{'='*80}")
                print("是否启动新的Chrome浏览器？(请手动运行)")
                print(f"{'='*80}\n")

                raise Exception("无法连接到Chrome，请检查Chrome是否用调试端口启动")

        else:
            # 启动新的Chromium浏览器
            print("🚀 启动新的Chrome浏览器...")
            self.browser = await self.playwright.chromium.launch(
                headless=self.headless,
                args=[
                    '--disable-blink-features=AutomationControlled',
                    '--no-sandbox',
                    '--disable-setuid-sandbox',
                    '--disable-dev-shm-usage',
                    '--disable-web-security',
                    '--disable-features=IsolateOrigins,site-per-process',
                ]
            )

            # 创建浏览器上下文（模拟真实用户）
            self.context = await self.browser.new_context(
                viewport={'width': 1920, 'height': 1080},
                user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
                locale='zh-CN',
                timezone_id='Asia/Shanghai',
                device_scale_factor=1,
                is_mobile=False,
                has_touch=False,
                # 设置更多浏览器特征以绕过检测
                permissions=['geolocation'],
                geolocation={'latitude': 30.259, 'longitude': 120.219},  # 杭州坐标
                color_scheme='light',
            )

            # 创建页面
            self.page = await self.context.new_page()

            # 注入反检测脚本
            await self._inject_anti_detection_script()

        # 拦截响应
        await self._setup_response_interceptor()

        # 设置反爬虫检测
        await self._setup_anti_spider_detection()

        print("✓ 浏览器准备完成")

    async def _setup_response_interceptor(self):
        """设置响应拦截器"""
        self.responses = {}

        async def handle_response(response):
            url = response.url

            # 拦截详情页HTML（移除content-type限制，直接拦截item.taobao.com/item.htm）
            if 'item.taobao.com/item.htm' in url or 'detail.tmall.com/item.htm' in url:
                try:
                    text = await response.text()
                    if len(text) > 10000:  # 只记录完整的HTML
                        self.responses['item_html'] = text
                        print(f"✓ 捕获商品详情页HTML ({len(text)} bytes)")
                        # 保存到调试目录
                        if self.current_item_debug_dir:
                            self._save_debug_file('intercepted_item_html.html', text, "拦截的商品HTML")
                except Exception as e:
                    pass

            # 拦截mtop API - 放宽条件，记录所有重要的mtop API
            if 'h5api.m.taobao.com/h5/mtop' in url:
                try:
                    text = await response.text()
                    # 拦截所有包含data或ret的mtop响应
                    if 'data' in text or 'ret' in text:
                        data = json.loads(text)
                        api_name = data.get('api', 'unknown')

                        # 优先保存商品详情相关的API
                        if 'detail' in api_name or 'item' in api_name or 'sku' in api_name:
                            self.responses['mtop_detail'] = data
                            print(f"✓ 捕获商品详情mtop API: {api_name}")

                            # 保存到调试目录
                            if self.current_item_debug_dir:
                                self._save_debug_json(f'mtop_{api_name}.json', data, f"mtop API ({api_name})")

                        # 保存第一个mtop响应（之前的行为）
                        if 'mtop' not in self.responses:
                            self.responses['mtop'] = data
                            print(f"✓ 捕获mtop API响应: {api_name}")

                        # 保存所有mtop响应到调试目录（如果目录存在）
                        if self.current_item_debug_dir:
                            self._save_debug_json(f'mtop_{api_name}.json', data, f"mtop API ({api_name})")

                except Exception as e:
                    pass

        self.page.on('response', handle_response)

    async def _setup_anti_spider_detection(self):
        """设置反爬虫检测机制"""
        async def handle_request(request):
            self.request_count += 1

            # 检测可能的风控请求
            url = request.url.lower()
            anti_spider_keywords = ['umid', 'fingerprint', 'risk', 'verify', 'captcha', 'challenge', 'acquire']
            if any(keyword in url for keyword in anti_spider_keywords):
                print(f"⚠️ [反爬检测] 检测到风控请求: {url[:100]}")
                self.detection_signs.append({
                    'type': 'risk_request',
                    'url': url,
                    'timestamp': time.time()
                })
                self.warning_count += 1

        self.page.on('request', handle_request)

    async def random_delay(self, min_sec: float = 0.5, max_sec: float = 2.0):
        """随机延迟，避免固定时间间隔被检测"""
        delay = random.uniform(min_sec, max_sec)
        # 添加微小的随机波动，使延迟更自然
        delay += random.uniform(-0.1, 0.1)
        await asyncio.sleep(delay)

    async def simulate_mouse_move(self):
        """模拟鼠标移动，使用贝塞尔曲线轨迹更自然"""
        try:
            # 随机移动3-5次
            moves = random.randint(3, 5)
            for i in range(moves):
                start_x, start_y = random.randint(100, 1820), random.randint(100, 980)
                end_x, end_y = random.randint(100, 1820), random.randint(100, 980)

                # 控制点，用于贝塞尔曲线
                ctrl_x = (start_x + end_x) / 2 + random.randint(-200, 200)
                ctrl_y = (start_y + end_y) / 2 + random.randint(-200, 200)

                # 分步移动，模拟真实鼠标轨迹
                steps = random.randint(10, 20)
                for step in range(steps):
                    t = step / steps
                    # 二次贝塞尔曲线
                    x = (1 - t) ** 2 * start_x + 2 * (1 - t) * t * ctrl_x + t ** 2 * end_x
                    y = (1 - t) ** 2 * start_y + 2 * (1 - t) * t * ctrl_y + t ** 2 * end_y
                    await self.page.mouse.move(x, y)
                    await asyncio.sleep(random.uniform(0.01, 0.03))

                await self.random_delay(0.2, 0.5)
            print(f"✓ 模拟鼠标移动 ({moves}次，贝塞尔曲线轨迹)")
        except Exception as e:
            print(f"⚠️ 鼠标移动模拟失败: {e}")

    async def simulate_scroll(self):
        """模拟滚动，使用变速滚动更自然"""
        try:
            # 随机滚动3-5次
            scrolls = random.randint(3, 5)
            for i in range(scrolls):
                scroll_y = random.randint(200, 1000)

                # 分步滚动，模拟真实用户变速滚动
                steps = random.randint(3, 5)
                for step in range(steps):
                    step_scroll = scroll_y // steps
                    await self.page.evaluate(f'window.scrollBy({{top: {step_scroll}, behavior: "smooth"}})')
                    await asyncio.sleep(random.uniform(0.1, 0.3))

                await self.random_delay(0.5, 1.5)
            print(f"✓ 模拟页面滚动 ({scrolls}次，变速滚动)")

            # 滚动回顶部
            await self.page.evaluate('() => window.scrollTo({top: 0, behavior: "smooth"})')
            await self.random_delay(0.5, 1.0)
        except Exception as e:
            print(f"⚠️ 滚动模拟失败: {e}")

    async def simulate_hover(self, selector: str):
        """模拟鼠标悬停"""
        try:
            element = await self.page.wait_for_selector(selector, timeout=5000)
            await element.hover()
            await self.random_delay(0.3, 0.8)
            print(f"✓ 模拟鼠标悬停: {selector}")
        except Exception as e:
            print(f"⚠️ 悬停失败 ({selector}): {e}")

    async def check_for_captcha(self) -> bool:
        """
        检测是否出现验证码

        Returns:
            True表示检测到验证码
        """
        try:
            # 检查常见的验证码特征
            captcha_indicators = [
                '验证码',
                'captcha',
                '滑动验证',
                'click challenge',
                '人机验证'
            ]

            page_text = await self.page.evaluate('''() => document.body.innerText''')

            for indicator in captcha_indicators:
                if indicator.lower() in page_text.lower():
                    print(f"⚠️ [反爬检测] 检测到验证码: {indicator}")
                    self.detection_signs.append({
                        'type': 'captcha',
                        'indicator': indicator,
                        'timestamp': time.time()
                    })
                    return True

            # 检查验证码相关元素
            captcha_selectors = [
                '.captcha',
                '#captcha',
                '[class*="captcha"]',
                '[id*="captcha"]',
                '[class*="verify"]',
                '[class*="slider"]'
            ]

            for selector in captcha_selectors:
                element = await self.page.query_selector(selector)
                if element:
                    is_visible = await element.is_visible()
                    if is_visible:
                        print(f"⚠️ [反爬检测] 检测到验证码元素: {selector}")
                        self.detection_signs.append({
                            'type': 'captcha_element',
                            'selector': selector,
                            'timestamp': time.time()
                        })
                        return True

            return False

        except Exception as e:
            print(f"⚠️ 验证码检测失败: {e}")
            return False

    async def check_for_blocking(self) -> bool:
        """
        检测是否被屏蔽或限流

        Returns:
            True表示被屏蔽
        """
        try:
            page_text = await self.page.evaluate('''() => document.body.innerText''')
            url = self.page.url

            # 检查常见的屏蔽提示
            blocking_keywords = [
                '访问过于频繁',
                '系统繁忙',
                '请稍后再试',
                '您的访问被限制',
                '您的请求过于频繁',
                '风控',
                'security',
                'blocked',
                'rate limit'
            ]

            for keyword in blocking_keywords:
                if keyword.lower() in page_text.lower():
                    print(f"⚠️ [反爬检测] 检测到屏蔽: {keyword}")
                    self.detection_signs.append({
                        'type': 'blocking',
                        'keyword': keyword,
                        'url': url,
                        'timestamp': time.time()
                    })
                    self.error_count += 1
                    return True

            return False

        except Exception as e:
            print(f"⚠️ 屏蔽检测失败: {e}")
            return False

    async def handle_anti_spider_detection(self) -> bool:
        """
        处理反爬虫检测

        Returns:
            True表示已处理，False表示无法处理
        """
        if not self.detection_signs:
            return True

        print(f"\n⚠️ 检测到 {len(self.detection_signs)} 个反爬虫迹象")

        # 检查最近一次检测
        latest = self.detection_signs[-1]
        detection_type = latest.get('type')

        if detection_type == 'captcha':
            print("\n[反爬处理] 检测到验证码")
            print("建议操作:")
            print("  1. 手动在浏览器中完成验证码")
            print("  2. 验证完成后按 Enter 继续")
            print("  3. 或按 Ctrl+C 退出")

            # 等待用户手动处理
            input("按 Enter 继续（假设已手动完成验证码）...")

            # 清空检测记录
            self.detection_signs = []
            return True

        elif detection_type == 'blocking':
            print("\n[反爬处理] 检测到访问限制")
            print(f"  建议等待 {random.randint(30, 60)} 秒后重试...")

            # 等待一段时间
            wait_time = random.randint(30, 60)
            for remaining in range(wait_time, 0, -1):
                print(f"\r等待中... {remaining}秒", end='', flush=True)
                await asyncio.sleep(1)
            print("\n")

            # 清空检测记录
            self.detection_signs = []
            return True

        elif detection_type == 'risk_request':
            print(f"\n[反爬处理] 检测到风控请求: {latest.get('url', '')[:80]}")
            print("  建议增加延迟时间，降低请求频率")

            # 增加额外延迟
            await asyncio.sleep(random.randint(5, 10))
            self.detection_signs.pop()  # 移除最后一次检测
            return True

        return False

    async def _inject_anti_detection_script(self):
        """注入反检测脚本，隐藏自动化特征"""
        try:
            await self.page.add_init_script('''
                // 覆盖navigator.webdriver
                Object.defineProperty(navigator, 'webdriver', {
                    get: () => undefined
                });

                // 覆盖Chrome对象
                window.chrome = {
                    runtime: {}
                };

                // 覆盖permissions
                const originalQuery = window.navigator.permissions.query;
                window.navigator.permissions.query = (parameters) => (
                    parameters.name === 'notifications' ?
                        Promise.resolve({ state: Notification.permission }) :
                        originalQuery(parameters)
                );

                // 覆盖plugins
                Object.defineProperty(navigator, 'plugins', {
                    get: () => [1, 2, 3, 4, 5]
                });

                // 覆盖languages
                Object.defineProperty(navigator, 'languages', {
                    get: () => ['zh-CN', 'zh', 'en']
                });
            ''')
            print("✓ 已注入反检测脚本")
        except Exception as e:
            print(f"⚠️ 反检测脚本注入失败: {e}")

    async def check_login_status(self) -> bool:
        """
        检查是否已登录淘宝

        Returns:
            True表示已登录，False表示未登录
        """
        try:
            # 方法1: 检查Cookie
            cookies = await self.context.cookies()
            login_cookies = [c for c in cookies if c.get('name') in ['cookie2', 'sg', 'unb', 'cna', 'isg']]
            has_login_cookies = len(login_cookies) > 0

            # 方法2: 检查页面元素
            page_check = await self.page.evaluate('''
                () => {
                    // 查找登录按钮（多种选择器）
                    const loginSelectors = [
                        '.login-btn',
                        '[data-spm-click*="login"]',
                        'a[href*="login.taobao.com"]',
                        '.site-nav-login',
                        '.J_Logout',
                        '.logout'
                    ];

                    for (let selector of loginSelectors) {
                        const el = document.querySelector(selector);
                        if (el) {
                            // 如果元素可见且包含"登录"文字，说明未登录
                            const text = el.innerText || el.textContent || '';
                            if (text.includes('登录') || text.includes('Login')) {
                                return false; // 未登录
                            }
                        }
                    }

                    // 查找用户信息元素（说明已登录）
                    const userSelectors = [
                        '.site-nav-user',
                        '.site-nav-nickname',
                        '[data-spm-click*="user"]',
                        '.user-nick'
                    ];

                    for (let selector of userSelectors) {
                        const el = document.querySelector(selector);
                        if (el) {
                            const text = el.innerText || el.textContent || '';
                            if (text && text.length > 0 && !text.includes('登录')) {
                                return true; // 已登录
                            }
                        }
                    }

                    return null; // 无法确定
                }
            ''')

            # 综合判断
            if page_check is True:
                print("✓ 检测到已登录状态（页面元素）")
                return True
            elif page_check is False:
                print("⚠️ 检测到未登录状态（页面元素）")
                return False
            else:
                # 页面无法判断，用Cookie判断
                if has_login_cookies:
                    print("✓ 检测到已登录状态（Cookie）")
                    return True
                else:
                    print("⚠️ 检测到未登录状态（Cookie）")
                    return False

        except Exception as e:
            print(f"⚠️ 检查登录状态失败: {e}")
            # 失败时用Cookie判断
            try:
                cookies = await self.context.cookies()
                login_cookies = [c for c in cookies if c.get('name') in ['cookie2', 'sg', 'unb', 'cna', 'isg']]
                has_login_cookies = len(login_cookies) > 0

                if has_login_cookies:
                    print("✓ 检测到已登录状态（Cookie备用）")
                    return True
                else:
                    print("⚠️ 检测到未登录状态（Cookie备用）")
                    return False
            except:
                return False

    async def wait_for_login(self, timeout: int = 300):
        """
        等待用户登录

        Args:
            timeout: 超时时间（秒）
        """
        print(f"\n{'='*80}")
        print(f"等待用户登录淘宝")
        print(f"{'='*80}")
        print(f"请在浏览器中完成登录操作")
        print(f"提示: 可以在当前页面或淘宝首页登录")
        print(f"超时时间: {timeout}秒")
        print(f"{'='*80}")

        # 不跳转，就在当前页面等待
        start_time = time.time()
        check_interval = 3  # 每3秒检查一次

        while (time.time() - start_time) < timeout:
            if await self.check_login_status():
                print("\n✓ 检测到登录成功！")
                await asyncio.sleep(2)
                return True

            # 显示剩余时间
            elapsed = int(time.time() - start_time)
            remaining = timeout - elapsed
            print(f"\r等待登录中... 已等待 {elapsed}秒，剩余 {remaining}秒", end='', flush=True)

            await asyncio.sleep(check_interval)

        print(f"\n❌ 等待登录超时（{timeout}秒）")
        return False

    async def visit_shop_page(self, shop_url: str, check_login: bool = True):
        """
        访问商家页面

        Args:
            shop_url: 商家页面URL
            check_login: 是否检查登录状态
        """
        print(f"\n{'='*80}")
        print(f"步骤1: 访问商家页面")
        print(f"{'='*80}")
        print(f"URL: {shop_url}")

        # 保存商家URL到调试目录
        if self.debug_dir:
            shop_info = {
                'shop_url': shop_url,
                'visit_time': datetime.now().isoformat()
            }
            self._save_debug_json('shop_info.json', shop_info, "商家信息")

        # 访问页面（使用更宽松的等待条件）
        try:
            await self.page.goto(shop_url, wait_until='domcontentloaded', timeout=30000)
            print("✓ 页面开始加载")
        except Exception as e:
            print(f"⚠️ 页面加载超时，但继续尝试: {e}")

        # 额外等待，让页面完全加载
        await asyncio.sleep(3)

        # 检查当前URL
        current_url = self.page.url
        print(f"✓ 当前URL: {current_url}")

        # 检查登录状态
        if check_login:
            login_status = await self.check_login_status()

            if not login_status:
                print("\n⚠️ 检测到未登录状态")
                print(f"\n{'='*80}")
                print("请登录淘宝后继续")
                print(f"{'='*80}")
                print("提示:")
                print("  1. 在浏览器中点击登录按钮")
                print("  2. 或访问 https://www.taobao.com 登录")
                print("  3. 登录成功后脚本会自动检测并继续")
                print("\n如果检测不准，你可以:")
                print("  - 确认已经登录后，按 Ctrl+C 停止等待")
                print("  - 然后重新运行，使用 --skip-login-check 参数")
                print(f"{'='*80}\n")

                # 等待用户登录
                if not await self.wait_for_login(timeout=300):
                    print("\n⚠️ 未登录，继续尝试爬取...")
                else:
                    print("\n✓ 登录成功，继续爬取")
            else:
                print("\n✓ 已确认登录状态")

        # 保存商家页面引用
        self.shop_page = self.page

        # 模拟人类行为
        await self.simulate_mouse_move()
        await self.simulate_scroll()

        # 检查反爬虫检测
        if await self.check_for_captcha():
            await self.handle_anti_spider_detection()

        if await self.check_for_blocking():
            await self.handle_anti_spider_detection()

        # 保存商家页面HTML
        if self.debug_dir:
            try:
                html = await self.page.content()
                self._save_debug_file('shop_page.html', html, "商家页面HTML")
            except Exception as e:
                print(f"⚠️ 保存商家页面HTML失败: {e}")

        # 等待页面稳定
        await asyncio.sleep(2)

        print("✓ 商家页面加载完成")
        print(f"✓ 已保存商家页面引用（可以返回）")

    async def find_product_links(self) -> List[str]:
        """
        查找页面上的商品链接

        Returns:
            商品链接列表
        """
        print(f"\n{'='*80}")
        print(f"步骤2: 查找商品链接")
        print(f"{'='*80}")

        product_links = []

        # 方法1: 传统链接选择器
        traditional_selectors = [
            'a[href*="item.taobao.com/item.htm"]',
            'a[href*="detail.tmall.com"]',
            'a[href*="item.taobao.com/item?id="]',
            'a[href*="detail.tmall.com/item.htm"]',
        ]

        for selector in traditional_selectors:
            try:
                elements = await self.page.query_selector_all(selector)
                print(f"  选择器 '{selector}' 找到 {len(elements)} 个元素")

                for element in elements:
                    href = await element.get_attribute('href')
                    if href and ('item.taobao.com' in href or 'detail.tmall.com' in href):
                        if href not in product_links:
                            product_links.append(href)

                if product_links:
                    break
            except Exception as e:
                print(f"  选择器 '{selector}' 失败: {e}")

        # 方法2: 如果没有找到传统链接，使用JavaScript查找点击元素
        if not product_links:
            print("  未找到传统链接，尝试JavaScript查找...")
            product_links = await self._find_products_by_javascript()

        # 方法3: 如果还是没找到，尝试点击商品卡片来获取链接
        if not product_links:
            print("  JavaScript查找也无果，尝试点击卡片获取链接...")
            product_links = await self._find_products_by_clicking()

        print(f"✓ 找到 {len(product_links)} 个商品链接")

        # 保存商品链接到调试目录
        if self.debug_dir and product_links:
            links_info = {
                'total_links': len(product_links),
                'links': product_links,
                'timestamp': datetime.now().isoformat()
            }
            self._save_debug_json('product_links.json', links_info, "商品链接")

        return product_links

    async def _find_products_by_javascript(self) -> List[str]:
        """
        使用JavaScript查找商品卡片（处理现代前端框架）

        Returns:
            商品链接列表
        """
        links = []

        try:
            # 通过JavaScript查找可能的商品卡片和点击事件
            cards_info = await self.page.evaluate('''
                () => {
                    const results = [];
                    const processedHrefs = new Set();

                    // 1. 查找所有带有商品特征的选择器
                    const selectors = [
                        'a[href*="item.taobao.com"]',
                        'a[href*="detail.tmall.com"]',
                        'a[href*="tmall.hk"]',
                        '[class*="cardContainer"]',
                        '[class*="skuSelector"]',
                        '[data-item-id]',
                        '[data-id]'
                    ];

                    for (let selector of selectors) {
                        const elements = document.querySelectorAll(selector);
                        elements.forEach(el => {
                            const href = el.href || el.getAttribute('href') || el.getAttribute('data-href');
                            const dataId = el.getAttribute('data-id') || el.getAttribute('data-item-id');

                            if (href && (href.includes('item.taobao.com') || 
                                        href.includes('detail.tmall.com'))) {
                                if (!processedHrefs.has(href)) {
                                    processedHrefs.add(href);
                                    results.push({
                                        type: 'link',
                                        href: href,
                                        selector: selector
                                    });
                                }
                            } else if (dataId) {
                                // 可能是ID格式的商品，尝试构建链接
                                results.push({
                                    type: 'data-id',
                                    id: dataId,
                                    selector: selector,
                                    element: el.className
                                });
                            }
                        });
                    }

                    // 2. 查找所有包含图片和价格的容器（现代前端商品卡片）
                    const allDivs = document.querySelectorAll('div');
                    for (let div of allDivs) {
                        // 检查是否包含商品图片（支持多种域名）
                        const imgs = div.querySelectorAll('img[src*="alicdn.com"]');
                        if (imgs.length === 0) continue;

                        // 检查是否包含价格符号或price类
                        const hasPrice = div.textContent.includes('¥') || 
                                        div.innerHTML.includes('price') ||
                                        div.querySelector('[class*="price"]');

                        // 检查是否包含标题文字（避免过长的容器）
                        const text = div.textContent.trim();
                        const hasTitle = text.length > 5 && text.length < 500;

                        // 检查是否有商品卡片的特征类名
                        const className = div.className || '';
                        const isProductCard = className.includes('cardContainer') ||
                                              className.includes('skuSelector') ||
                                              className.includes('descContainer') ||
                                              className.includes('priceContainer');

                        // 特殊处理：如果是cardContainer类名，优先处理
                        if (isProductCard && hasPrice) {
                            // 查找spm-anchor-id来识别商品
                            const spmAnchor = div.querySelector('[data-spm-anchor-id]');
                            
                            if (spmAnchor) {
                                const spmId = spmAnchor.getAttribute('data-spm-anchor-id');
                                // 从spm-anchor-id中提取可能的商品ID
                                // 格式通常是: a21xtw.xxx.product_shelf.i0.xxx
                                if (spmId && spmId.includes('product_shelf')) {
                                    results.push({
                                        type: 'card-product',
                                        className: div.className,
                                        hasSpm: true,
                                        spmAnchorId: spmId
                                    });
                                }
                            }
                        }

                        // 通用商品卡片识别
                        if (hasPrice && hasTitle && !isProductCard) {
                            // 查找点击事件或链接
                            const link = div.querySelector('a[href]');
                            const onClick = div.getAttribute('onclick');
                            const hasDataId = div.hasAttribute('data-id');
                            
                            if (link && link.href) {
                                const href = link.href;
                                if ((href.includes('item.taobao.com') || 
                                     href.includes('detail.tmall.com')) &&
                                    !processedHrefs.has(href)) {
                                    processedHrefs.add(href);
                                    results.push({
                                        type: 'card-link',
                                        href: href,
                                        className: div.className
                                    });
                                }
                            } else if (onClick || hasDataId) {
                                // 有点击事件或data-id的卡片
                                const itemId = div.getAttribute('data-id') || 
                                              div.getAttribute('data-item-id') ||
                                              div.querySelector('[data-item-id]')?.getAttribute('data-item-id');
                                
                                if (itemId && !results.find(r => r.id === itemId)) {
                                    results.push({
                                        type: 'card-click',
                                        id: itemId,
                                        className: div.className,
                                        hasOnClick: !!onClick
                                    });
                                }
                            }
                        }

                        // 限制扫描数量
                        if (results.length >= 30) break;
                    }

                    return results;
                }
            ''')

            print(f"  JavaScript找到 {len(cards_info)} 个商品元素")

            # 处理找到的元素
            for i, card in enumerate(cards_info[:20]):  # 限制前20个
                if card.get('type') == 'link' or card.get('type') == 'card-link':
                    href = card.get('href')
                    # 修复相对URL
                    if href and href.startswith('//'):
                        href = 'https:' + href
                    if href and href not in links:
                        print(f"  商品{i+1}: {href[:80]}")
                        links.append(href)
                elif card.get('type') == 'data-id' or card.get('type') == 'card-click':
                    item_id = card.get('id')
                    # 尝试构建商品链接
                    if item_id and isinstance(item_id, str) and item_id.isdigit():
                        # 根据当前页面判断是淘宝还是天猫
                        current_url = self.page.url
                        if 'tmall.com' in current_url:
                            product_url = f"https://detail.tmall.com/item.htm?id={item_id}"
                        else:
                            product_url = f"https://item.taobao.com/item.htm?id={item_id}"

                        if product_url not in links:
                            print(f"  商品{i+1}: {product_url} (从ID构建)")
                            links.append(product_url)
                elif card.get('type') == 'card-product':
                    # 卡片商品，尝试点击来获取链接
                    print(f"  商品{i+1}: [card-product类型] {card.get('className')[:50]}")

        except Exception as e:
            print(f"  JavaScript查找失败: {e}")
            import traceback
            traceback.print_exc()

        return links

    async def _find_products_by_clicking(self) -> List[str]:
        """
        通过点击商品卡片来获取商品链接
        处理没有直接链接，但可以点击的商品卡片

        Returns:
            商品链接列表
        """
        links = []
        
        try:
            # 查找可能的商品卡片
            card_selectors = [
                '[class*="cardContainer"]',
                '[class*="skuSelector"]',
                '[data-spm-anchor-id*="product_shelf"]'
            ]
            
            for selector in card_selectors:
                try:
                    # 保存当前页面URL
                    original_url = self.page.url
                    
                    # 查找所有卡片元素
                    cards = await self.page.query_selector_all(selector)
                    
                    if len(cards) == 0:
                        continue
                    
                    print(f"  找到 {len(cards)} 个卡片元素 (选择器: {selector})")
                    
                    # 点击卡片并等待页面跳转
                    for i, card in enumerate(cards[:5]):  # 只测试前5个
                        try:
                            # 尝试点击卡片
                            await asyncio.sleep(1)  # 短暂等待
                            
                            # 使用JavaScript点击（更可靠）
                            success = await self.page.evaluate('''(el) => {
                                try {
                                    el.click();
                                    return true;
                                } catch(e) {
                                    return false;
                                }
                            }''', card)
                            
                            if success:
                                print(f"  已点击卡片 {i+1}")
                                
                                # 等待页面跳转或URL变化
                                await asyncio.sleep(2)
                                
                                # 检查URL是否变化
                                current_url = self.page.url
                                if current_url != original_url:
                                    # 页面已跳转，检查是否是商品页
                                    if 'item.taobao.com' in current_url or 'detail.tmall.com' in current_url:
                                        links.append(current_url)
                                        print(f"    成功跳转到: {current_url[:80]}")
                                        
                                        # 返回商家页面
                                        await self.page.goto(original_url)
                                        await asyncio.sleep(2)
                                        break
                                else:
                                    # 可能是新标签页打开，查找新标签
                                    new_pages = [p for p in self.context.pages if p != self.page]
                                    if new_pages:
                                        new_page = new_pages[-1]
                                        new_url = new_page.url
                                        if 'item.taobao.com' in new_url or 'detail.tmall.com' in new_url:
                                            links.append(new_url)
                                            print(f"    在新标签页打开: {new_url[:80]}")
                                            # 关闭新标签
                                            await new_page.close()
                                            break
                        except Exception as e:
                            print(f"  点击卡片 {i+1} 失败: {e}")
                            continue
                    
                    # 如果找到了链接，就返回
                    if links:
                        break
                        
                except Exception as e:
                    print(f"  选择器 '{selector}' 失败: {e}")
                    continue
                    
        except Exception as e:
            print(f"  点击卡片获取链接失败: {e}")
            import traceback
            traceback.print_exc()
        
        return links

    async def click_product_link(self, product_url: str, open_in_new_tab: bool = None):
        """
        点击商品链接

        Args:
            product_url: 商品URL
            open_in_new_tab: 是否在新标签页打开（None自动判断，True强制新标签页，False强制当前页）
        """
        print(f"\n{'='*80}")
        print(f"步骤3: 点击商品链接")
        print(f"{'='*80}")
        print(f"商品URL: {product_url}")

        # 自动判断打开方式：连接已存在Chrome时，尽量使用新标签页
        if open_in_new_tab is None:
            if self.connect_existing and len(self.context.pages) > 1:
                # 已连接Chrome且有多个标签页，使用新标签页
                open_in_new_tab = True
            else:
                # 其他情况，看是否需要返回商家页
                open_in_new_tab = (self.shop_page is not None)

        print(f"打开方式: {'新标签页' if open_in_new_tab else '当前标签页'}")

        # 为当前商品创建调试目录
        current_item_index = getattr(self, '_current_item_index', 0)
        await self._create_item_debug_dir(current_item_index, product_url)

        if open_in_new_tab:
            # 在新标签页打开
            try:
                # 使用页面上下文创建新标签页
                new_page = await self.context.new_page()

                # 在新标签页中访问商品页面（使用更宽松的等待条件）
                try:
                    await new_page.goto(product_url, wait_until='domcontentloaded', timeout=30000)
                    print("✓ 在新标签页打开商品页面成功")
                except Exception as e:
                    print(f"⚠️ 页面加载超时，但继续: {e}")

                # 更新当前页面为新标签页
                self.page = new_page

            except Exception as e:
                print(f"⚠️ 新标签页打开失败: {e}")
                print("🔄 降级到当前页面打开...")

                # 降级到在当前页面打开
                try:
                    if self.connect_existing and len(self.context.pages) > 0:
                        await self.context.pages[0].goto(product_url, wait_until='domcontentloaded', timeout=30000)
                        self.page = self.context.pages[0]
                    else:
                        await self.page.goto(product_url, wait_until='domcontentloaded', timeout=30000)
                    print("✓ 降级到当前页面打开成功")
                except Exception as e2:
                    print(f"❌ 当前页面打开也失败: {e2}")
                    return
        else:
            # 在当前页面直接访问
            try:
                await self.page.goto(product_url, wait_until='domcontentloaded', timeout=30000)
                print("✓ 直接访问商品页面成功")
            except Exception as e:
                print(f"⚠️ 直接访问失败: {e}")
                return

        # 等待页面加载
        await asyncio.sleep(5)

        # 检查当前URL
        current_url = self.page.url
        print(f"✓ 当前URL: {current_url}")

        # 保存URL信息
        if self.current_item_debug_dir:
            url_info = {
                'original_url': product_url,
                'current_url': current_url,
                'open_in_new_tab': open_in_new_tab
            }
            self._save_debug_json('url_info.json', url_info, "URL信息")

        # 模拟人类行为
        await self.simulate_mouse_move()
        await self.simulate_scroll()

        # 保存初始页面状态（加载后）
        await self._save_page_html('page_after_load.html')
        await self._save_page_screenshot('screenshot_after_load.png')

        # 检查反爬虫检测
        captcha_detected = await self.check_for_captcha()
        if captcha_detected:
            print("\n⚠️ 检测到验证码！")
            print("请手动在浏览器中完成验证码验证，然后按Enter继续...")
            input("验证完成后按Enter...")
            # 验证码处理后保存页面
            await self._save_page_html('page_after_captcha.html')
            await self._save_page_screenshot('screenshot_after_captcha.png')

        if await self.check_for_blocking():
            await self.handle_anti_spider_detection()
            # 屏蔽处理后保存页面
            await self._save_page_html('page_after_blocking.html')
            await self._save_page_screenshot('screenshot_after_blocking.png')

        # 额外等待（非常重要！）
        print("⏳ 等待页面完全加载（10秒）...")
        await asyncio.sleep(10)

    async def close_item_page(self):
        """关闭当前商品详情页标签，返回商家页面"""
        print(f"\n{'='*80}")
        print(f"关闭商品详情页，返回商家页面")
        print(f"{'='*80}")

        try:
            # 检查当前是否在商家页面
            if self.page == self.shop_page:
                print("✓ 当前已在商家页面")
                return

            # 如果没有保存商家页面，或者商家页面已关闭，不关闭当前页
            if not self.shop_page or self.shop_page.is_closed():
                print("⚠️ 商家页面引用无效，保持当前页面")
                return

            # 关闭当前商品详情页标签（如果它不是商家页面）
            if self.page != self.shop_page and not self.page.is_closed():
                await self.page.close()
                print("✓ 已关闭商品详情页")

            # 切换回商家页面
            if self.shop_page and not self.shop_page.is_closed():
                self.page = self.shop_page
                await self.page.bring_to_front()
                print("✓ 已切换回商家页面")

                # 简单的随机延迟
                await self.random_delay(1, 2)

                # 模拟人类在商家页面的行为
                await self.simulate_mouse_move()
            else:
                print("⚠️ 商家页面已关闭，无法返回")

        except Exception as e:
            print(f"⚠️ 返回商家页面失败: {e}")

    async def extract_item_data(self) -> Dict:
        """
        提取商品详情数据

        Returns:
            商品数据字典
        """
        print(f"\n{'='*80}")
        print(f"步骤4: 提取商品数据")
        print(f"{'='*80}")

        data = {}

        # 从拦截的HTML中提取
        if 'item_html' in self.responses:
            print("✓ 从拦截的HTML中提取数据")
            html_data = self._extract_from_html(self.responses['item_html'])
            data = {**data, **html_data}

            # 保存拦截的HTML
            if self.current_item_debug_dir:
                self._save_debug_file('intercepted_html.html', self.responses['item_html'], "拦截的HTML")
        else:
            print("⚠️ 未拦截到商品详情页HTML")

        # 从mtop API中提取（优先处理商品详情API）
        mtop_responses = [k for k in self.responses.keys() if k.startswith('mtop')]
        print(f"✓ 找到 {len(mtop_responses)} 个mtop响应")

        for mtop_key in mtop_responses:
            if mtop_key == 'mtop_detail':
                # 优先处理商品详情API
                print(f"  处理商品详情API: {mtop_key}")
                mtop_data = self._extract_from_mtop(self.responses[mtop_key])
                data = {**data, **mtop_data}
            elif mtop_key == 'mtop' and 'mtop_detail' not in self.responses:
                # 没有商品详情API时，使用默认mtop
                print(f"  处理默认mtop API")
                mtop_data = self._extract_from_mtop(self.responses[mtop_key])
                data = {**data, **mtop_data}

            # 保存所有mtop数据到调试目录
            if self.current_item_debug_dir:
                self._save_debug_json(f'{mtop_key}.json', self.responses[mtop_key], f"{mtop_key}响应")

        # 从页面DOM中提取
        dom_data = await self._extract_from_dom()
        data = {**data, **dom_data}

        # 保存所有提取的数据
        if self.current_item_debug_dir:
            # 保存最终提取的数据
            self._save_debug_json('extracted_data.json', data, "提取的最终数据")

            # 保存响应摘要
            response_summary = {
                'has_item_html': 'item_html' in self.responses,
                'mtop_responses': mtop_responses,
                'total_data_fields': len(data),
                'data_keys': list(data.keys())
            }
            self._save_debug_json('response_summary.json', response_summary, "响应摘要")

        print(f"\n✓ 最终提取了 {len(data)} 个字段: {list(data.keys())}")
        return data

    def _extract_from_html(self, html: str) -> Dict:
        """从HTML中提取数据"""
        import re
        data = {}

        # 【优先】从script标签中提取loaderData（最完整的数据源）
        script_data = self._extract_from_script(html)
        if script_data:
            print("✓ 从script中提取到完整数据")
            data = {**data, **script_data}
        else:
            print("⚠️ script中未找到完整数据，使用传统正则提取")

        # 提取商品ID
        m = re.search(r'"itemId"\s*:\s*"(\d+)"', html)
        if not m:
            m = re.search(r'item\.htm\?id=(\d+)', html)
        if m:
            data['itemId'] = m.group(1)
            print(f"  ✓ 提取到itemId: {m.group(1)}")

        # 提取标题
        m = re.search(r'"title"\s*:\s*"([^"]{20,200})"', html)
        if not m:
            # 尝试其他格式
            m = re.search(r'<title>([^<]+)</title>', html)
        if m:
            data['title'] = m.group(1)
            print(f"  ✓ 提取到title: {m.group(1)[:50]}")

        # 提取价格
        m = re.search(r'"priceMoney"\s*:\s*(\d+)', html)
        if not m:
            m = re.search(r'"price"\s*:\s*"?(\d+\.?\d*)"?', html)
        if m:
            data['price'] = m.group(1)
            print(f"  ✓ 提取到price: {m.group(1)}")

        # 提取销量
        m = re.search(r'"vagueSellCount"\s*:\s*"([^"]+)"', html)
        if m:
            data['vagueSellCount'] = m.group(1)
            print(f"  ✓ 提取到vagueSellCount: {m.group(1)}")

        # 提取图片
        m = re.search(r'"images"\s*:\s*(\[[^\]]+\])', html)
        if m:
            try:
                data['images'] = json.loads(m.group(1))
                print(f"  ✓ 提取到images: {len(data['images'])}张")
            except:
                pass

        # 提取店铺名称
        m = re.search(r'"shopName"\s*:\s*"([^"]+)"', html)
        if m:
            data['shopName'] = m.group(1)
            print(f"  ✓ 提取到shopName: {m.group(1)}")

        print(f"  总共从HTML提取到 {len(data)} 个字段")
        return data

    def _extract_from_script(self, html: str) -> Dict:
        """
        从HTML的script标签中提取loaderData（完整数据）
        这是最可靠的数据源，包含seller、item、skuBase、skuCore、componentsVO
        支持多种格式的提取方法
        """
        import re
        data = {}

        # 查找所有script标签
        scripts = re.findall(r'<script[^>]*>(.*?)</script>', html, re.DOTALL)
        print(f"  找到 {len(scripts)} 个script标签")

        # 保存所有script标签到调试目录
        if self.current_item_debug_dir:
            scripts_info = []
            for i, script in enumerate(scripts):
                scripts_info.append({
                    'index': i,
                    'length': len(script),
                    'has_loaderData': 'loaderData' in script,
                    'has_seller': 'seller' in script,
                    'has_item': 'item' in script,
                    'preview': script[:200]
                })
            self._save_debug_json('scripts_analysis.json', scripts_info, "Script标签分析")

        # 查找包含关键字的script（支持多种情况）
        for i, script in enumerate(scripts):
            # 查找包含seller、item、loaderData等关键字的大script
            has_keywords = ('seller' in script and 'item' in script and 
                           ('loaderData' in script or len(script) > 50000))
            
            if has_keywords:
                print(f"  找到目标script (索引: {i}), 大小: {len(script)} bytes")

                # 保存目标script
                if self.current_item_debug_dir:
                    self._save_debug_file(f'target_script_{i}.js', script, f"目标Script (索引{i})")

                # 尝试多种提取方法
                json_data = None
                
                # 方法1: var b = {...};
                match = re.search(r'var\s+b\s*=\s*(\{.*?\});', script, re.DOTALL)
                if match:
                    try:
                        json_str = match.group(1)
                        json_data = json.loads(json_str)
                        print(f"  [OK] 使用方法1提取: var b = {{...}}")
                    except Exception as e:
                        print(f"  [X] 方法1失败: {e}")

                # 方法2: 从seller字段往回扩展
                if not json_data:
                    seller_idx = script.find('"seller"')
                    if seller_idx > 0:
                        start_idx = script[:seller_idx].rfind('{')
                        if start_idx > 0:
                            try:
                                balance = 1
                                end_idx = start_idx + 1
                                while end_idx < len(script) and balance > 0:
                                    if script[end_idx] == '{':
                                        balance += 1
                                    elif script[end_idx] == '}':
                                        balance -= 1
                                    end_idx += 1
                                
                                if balance == 0:
                                    json_str = script[start_idx:end_idx]
                                    json_data = json.loads(json_str)
                                    print(f"  [OK] 使用方法2提取: 从seller扩展")
                            except Exception as e:
                                print(f"  [X] 方法2失败: {e}")

                # 方法3: 直接匹配loaderData对象
                if not json_data:
                    match = re.search(r'"loaderData"\s*:\s*(\{.*?\}\s*,\s*"routePath")', script, re.DOTALL)
                    if match:
                        try:
                            json_str = match.group(1)
                            # 添加外层结构
                            wrapper_str = f'{{"loaderData": {json_str}}}'
                            json_data = json.loads(wrapper_str)
                            print(f"  [OK] 使用方法3提取: 匹配loaderData")
                        except Exception as e:
                            print(f"  [X] 方法3失败: {e}")

                # 方法4: 宽松匹配包含ssrItemId的对象
                if not json_data:
                    match = re.search(r'"loaderData"\s*:\s*(\{.*?"ssrItemId".*?\})', script, re.DOTALL)
                    if match:
                        try:
                            json_str = match.group(1)
                            wrapper_str = f'{{"loaderData": {json_str}}}'
                            json_data = json.loads(wrapper_str)
                            print(f"  [OK] 使用方法4提取: 宽松匹配")
                        except Exception as e:
                            print(f"  [X] 方法4失败: {e}")

                # 提取数据
                if json_data:
                    try:
                        # 递归查找需要的字段
                        def find_fields(obj, path="", results=None):
                            if results is None:
                                results = {}

                            if isinstance(obj, dict):
                                for key, value in obj.items():
                                    new_path = f"{path}.{key}" if path else key

                                    if key in ['seller', 'item', 'skuBase', 'skuCore', 'componentsVO']:
                                        results[key] = value
                                        print(f"    [OK] 找到字段: {key}")

                                    find_fields(value, new_path, results)
                            elif isinstance(obj, list):
                                for idx, item in enumerate(obj):
                                    find_fields(item, f"{path}[{idx}]", results)

                            return results

                        fields = find_fields(json_data)
                        data = {**data, **fields}
                        print(f"  [OK] 成功提取 {len(fields)} 个字段: {list(fields.keys())}")

                        # 保存完整的JSON数据
                        if self.current_item_debug_dir:
                            self._save_debug_json(f'extracted_json_from_script_{i}.json', json_data, f"从Script提取的JSON (索引{i})")

                        return data

                    except Exception as e:
                        print(f"  [X] 解析JSON数据失败: {e}")
                        import traceback
                        traceback.print_exc()

        # 如果从script标签中没找到，尝试直接从HTML中查找var b = (不在script标签内的情况)
        print(f"  [!] 从script标签中未找到，尝试直接从HTML提取...")
        match = re.search(r'var b = (\{.*?\});', html, re.DOTALL)
        if match:
            try:
                json_str = match.group(1)
                json_data = json.loads(json_str)
                print(f"  [OK] 从HTML直接提取var b")

                # 递归查找需要的字段
                def find_fields(obj, path="", results=None):
                    if results is None:
                        results = {}

                    if isinstance(obj, dict):
                        for key, value in obj.items():
                            new_path = f"{path}.{key}" if path else key

                            if key in ['seller', 'item', 'skuBase', 'skuCore', 'componentsVO']:
                                results[key] = value
                                print(f"    [OK] 找到字段: {key}")

                            find_fields(value, new_path, results)
                    elif isinstance(obj, list):
                        for idx, item in enumerate(obj):
                            find_fields(item, f"{path}[{idx}]", results)

                    return results

                fields = find_fields(json_data)
                data = {**data, **fields}
                print(f"  [OK] 成功提取 {len(fields)} 个字段: {list(fields.keys())}")

                # 保存完整的JSON数据
                if self.current_item_debug_dir:
                    self._save_debug_json('extracted_json_from_html.json', json_data, "从HTML提取的JSON")

                return data

            except Exception as e:
                print(f"  [X] 从HTML解析失败: {e}")

        return {}

    def _extract_from_mtop(self, mtop_data: Dict) -> Dict:
        """从mtop API响应中提取数据"""
        data = {}

        try:
            if not isinstance(mtop_data, dict):
                print(f"⚠️ mtop数据不是字典格式: {type(mtop_data)}")
                return data

            if 'data' in mtop_data:
                inner_data = mtop_data['data']
                api_name = mtop_data.get('api', 'unknown')
                print(f"  处理mtop API: {api_name}")

                # 提取seller信息
                if 'seller' in inner_data:
                    data['seller'] = inner_data['seller']
                    print(f"    ✓ 提取到seller信息")

                # 提取item信息
                if 'item' in inner_data:
                    data['item'] = inner_data['item']
                    print(f"    ✓ 提取到item信息")

                # 提取sku信息
                if 'skuCore' in inner_data:
                    data['skuCore'] = inner_data['skuCore']
                    print(f"    ✓ 提取到skuCore信息")

                if 'skuBase' in inner_data:
                    data['skuBase'] = inner_data['skuBase']
                    print(f"    ✓ 提取到skuBase信息")

                # 提取componentsVO（包含价格等）
                if 'componentsVO' in inner_data:
                    data['componentsVO'] = inner_data['componentsVO']
                    print(f"    ✓ 提取到componentsVO信息")

            # 保存整个mtop响应作为备份
            data['mtop_raw'] = mtop_data

        except Exception as e:
            print(f"⚠️ mtop数据提取失败: {e}")
            import traceback
            traceback.print_exc()

        if data:
            print(f"  总共从mtop提取到 {len(data)} 个字段")
        return data

    async def _extract_from_dom(self) -> Dict:
        """从DOM中提取数据"""
        data = {}

        try:
            # 提取标题
            title = await self.page.evaluate('''
                () => {
                    const el = document.querySelector('.tb-main-title');
                    return el ? el.innerText.trim() : null;
                }
            ''')
            if title:
                data['title'] = title

            # 提取价格
            price = await self.page.evaluate('''
                () => {
                    const el = document.querySelector('.tb-price');
                    return el ? el.innerText.trim() : null;
                }
            ''')
            if price:
                data['price'] = price

            # 提取销量
            sales = await self.page.evaluate('''
                () => {
                    const el = document.querySelector('.tb-count');
                    return el ? el.innerText.trim() : null;
                }
            ''')
            if sales:
                data['sales'] = sales

        except Exception as e:
            print(f"⚠️ DOM数据提取失败: {e}")

        return data

    async def crawl(self, shop_url: str, output_file: str = 'extracted_data.json', max_products: int = 1):
        """
        执行完整的爬取流程

        Args:
            shop_url: 商家页面URL
            output_file: 输出文件名
            max_products: 最大爬取商品数量（默认1）
        """
        try:
            # 启动浏览器
            await self.start()

            # 检查是否跳过登录检查
            skip_login_check = getattr(self, 'skip_login_check', False)

            # 创建调试目录
            self._create_debug_dir(shop_url)

            # 步骤1: 访问商家页面
            await self.visit_shop_page(shop_url, check_login=not skip_login_check)

            # 步骤2: 查找商品链接
            product_links = await self.find_product_links()

            if not product_links:
                print("❌ 未找到商品链接！")
                return

            # 限制爬取数量
            product_links = product_links[:max_products]
            print(f"\n准备爬取 {len(product_links)} 个商品")

            # 批量爬取
            all_results = []

            for idx, product_url in enumerate(product_links, 1):
                # 保存当前商品索引
                self._current_item_index = idx

                print(f"\n{'#'*80}")
                print(f"正在爬取第 {idx}/{len(product_links)} 个商品")
                print(f"{'#'*80}")

                try:
                    # 步骤3: 点击商品链接（在新标签页打开）
                    await self.click_product_link(product_url, open_in_new_tab=True)

                    # 步骤4: 提取商品数据
                    item_data = await self.extract_item_data()
                    item_data['product_url'] = product_url

                    all_results.append(item_data)

                    # 保存最终截图
                    if self.current_item_debug_dir:
                        await self._save_page_screenshot('screenshot_final.png')

                    # 步骤5: 关闭商品页，返回商家页面
                    if idx < len(product_links):  # 不是最后一个商品时才返回
                        await self.close_item_page()

                        # 每个商品之间增加随机延迟，避免高频请求被检测
                        print("⏳ 商品间随机延迟（3-8秒）...")
                        await asyncio.sleep(random.uniform(3, 8))
                    else:
                        print("\n最后一个商品，不返回商家页面")

                except Exception as e:
                    print(f"\n❌ 爬取第{idx}个商品失败: {e}")
                    import traceback
                    traceback.print_exc()

                    # 保存错误信息
                    if self.current_item_debug_dir:
                        error_info = {
                            'item_index': idx,
                            'product_url': product_url,
                            'error': str(e),
                            'traceback': traceback.format_exc(),
                            'timestamp': datetime.now().isoformat()
                        }
                        self._save_debug_json(f'error_item_{idx}.json', error_info, f"商品{idx}错误信息")

                    self.error_count += 1
                    continue

            # 步骤6: 保存数据
            print(f"\n{'='*80}")
            print(f"步骤6: 保存数据")
            print(f"{'='*80}")

            # 准备输出数据
            output_data = {
                'shop_url': shop_url,
                'crawl_time': time.strftime('%Y-%m-%d %H:%M:%S'),
                'total_products': len(all_results),
                'products': all_results
            }

            # 保存为JSON
            with open(output_file, 'w', encoding='utf-8') as f:
                json.dump(output_data, f, ensure_ascii=False, indent=2)

            print(f"✓ 数据已保存到: {output_file}")

            # 保存到调试目录
            if self.debug_dir:
                debug_output_file = os.path.join(self.debug_dir, output_file)
                with open(debug_output_file, 'w', encoding='utf-8') as f:
                    json.dump(output_data, f, ensure_ascii=False, indent=2)
                print(f"✓ 数据已保存到调试目录: {debug_output_file}")

                # 保存最终统计
                final_stats = {
                    'total_requests': self.request_count,
                    'total_errors': self.error_count,
                    'total_warnings': self.warning_count,
                    'anti_spider_detections': self.detection_signs,
                    'success_count': len(all_results),
                    'fail_count': self.error_count,
                    'end_time': datetime.now().isoformat()
                }
                self._save_debug_json('final_stats.json', final_stats, "最终统计")

            print(f"\n爬取统计:")
            print(f"  总商品数: {len(all_results)}")
            print(f"  总请求数: {self.request_count}")
            print(f"  错误次数: {self.error_count}")
            print(f"  警告次数: {self.warning_count}")
            print(f"  反爬虫检测次数: {len(self.detection_signs)}")

            if self.detection_signs:
                print(f"\n检测到的反爬虫迹象:")
                for sign in self.detection_signs:
                    print(f"  - {sign.get('type', 'unknown')}: {sign.get('url', sign.get('keyword', sign.get('indicator', '')))[:60]}")

            for idx, item in enumerate(all_results, 1):
                print(f"  商品{idx}: 提取了 {len(item)} 个字段")

        except Exception as e:
            print(f"\n❌ 爬取失败: {e}")
            import traceback
            traceback.print_exc()

        finally:
            await self.close()

    async def close(self):
        """关闭浏览器或断开连接"""
        if self.connect_existing:
            # 如果是连接已存在的浏览器，只断开连接，不关闭浏览器
            print("\n正在断开连接...")
            if self.browser:
                await self.browser.close()
            if hasattr(self, 'playwright'):
                await self.playwright.stop()
            print("✓ 已断开连接（浏览器保持运行）")
        else:
            # 如果是新启动的浏览器，关闭所有资源
            print("\n正在关闭浏览器...")
            if self.page:
                await self.page.close()
            if self.context:
                await self.context.close()
            if self.browser:
                await self.browser.close()
            if hasattr(self, 'playwright'):
                await self.playwright.stop()
            print("✓ 浏览器已关闭")


async def main():
    """主函数"""
    parser = argparse.ArgumentParser(description='淘宝商品详情爬虫')
    parser.add_argument('--shop-url', help='商家页面URL（如果不提供，则使用当前浏览器标签页的URL）')
    parser.add_argument('--headless', action='store_true', help='使用无头模式（不显示浏览器）')
    parser.add_argument('--output', default='extracted_data.json', help='输出文件名')
    parser.add_argument('--connect-existing', action='store_true', help='连接已存在的Chrome浏览器（需要先用--remote-debugging-port启动Chrome）')
    parser.add_argument('--debug-port', type=int, default=9222, help='Chrome调试端口（默认9222）')
    parser.add_argument('--max-products', type=int, default=1, help='最大爬取商品数量（默认1）')
    parser.add_argument('--skip-login-check', action='store_true', help='跳过登录检查（如果你已经登录，但检测不准时使用）')

    args = parser.parse_args()

    # 自动判断是否需要连接已有浏览器
    # 如果没有提供shop-url，必须连接已有浏览器
    if not args.shop_url and not args.connect_existing:
        print("\n⚠️ 未提供--shop-url，自动启用--connect-existing模式")
        print("   将使用当前浏览器标签页的URL")
        args.connect_existing = True

    # 如果没有提供shop-url，需要从当前浏览器获取URL
    shop_url = args.shop_url
    if not shop_url:
        print(f"\n{'='*80}")
        print("步骤0: 从当前浏览器获取商家页面URL")
        print(f"{'='*80}")
        
        # 临时启动Playwright连接
        temp_playwright = await async_playwright().start()
        try:
            # 连接到已存在的Chrome
            print(f"🔌 连接到Chrome（端口 {args.debug_port}）...")
            browser = await temp_playwright.chromium.connect_over_cdp(
                f"http://localhost:{args.debug_port}",
                timeout=10000
            )
            print("✓ 成功连接到Chrome")
            
            # 获取当前标签页的URL
            contexts = browser.contexts
            if contexts:
                context = contexts[0]
                pages = context.pages
                if pages:
                    page = pages[0]
                    shop_url = page.url
                    print(f"✓ 找到 {len(pages)} 个标签页")
                    print(f"✓ 当前标签页（第1个）:")
                    print(f"  URL: {shop_url}")
                    
                    # 获取页面标题
                    try:
                        page_title = await page.title()
                        print(f"  标题: {page_title}")
                    except:
                        pass
                    
                    # 如果有多个标签页，也显示其他标签页的URL
                    if len(pages) > 1:
                        print(f"\n  其他标签页:")
                        for i, p in enumerate(pages[1:5], 2):  # 最多显示5个
                            try:
                                p_title = await p.title()
                                print(f"    [{i}] {p_title[:50]}...")
                                print(f"        {p.url}")
                            except:
                                print(f"    [{i}] {p.url}")
                else:
                    print("❌ 没有找到打开的页面")
                    await temp_playwright.stop()
                    return
            else:
                print("❌ 没有找到浏览器上下文")
                await temp_playwright.stop()
                return
            
            # 断开临时连接
            await browser.close()
            await temp_playwright.stop()
            print("\n✓ 临时连接已断开")
            
        except Exception as e:
            print(f"❌ 连接浏览器失败: {e}")
            print("\n💡 请确保:")
            print("   1. Chrome已启动，并使用调试端口: chrome.exe --remote-debugging-port=9222")
            print("   2. 或者直接提供 --shop-url 参数")
            print(f"{'='*80}\n")
            await temp_playwright.stop()
            return
        
        print(f"\n{'='*80}")
        print(f"✓ 将使用以下URL作为商家页面:")
        print(f"  {shop_url}")
        print(f"{'='*80}\n")

    # 创建爬虫实例
    crawler = TaobaoCrawler(
        headless=args.headless,
        connect_existing=args.connect_existing,
        debug_port=args.debug_port
    )

    # 传递跳过登录检查选项
    if args.skip_login_check:
        print(f"\n{'='*80}")
        print(f"提示: 已跳过登录检查，假设已登录")
        print(f"{'='*80}\n")

    # 修改crawl方法接收skip_login_check参数
    # 通过临时修改实例属性传递
    crawler.skip_login_check = args.skip_login_check

    # 执行爬取
    await crawler.crawl(shop_url, args.output, args.max_products)

    print("\n✅ 爬取完成！")


if __name__ == '__main__':
    asyncio.run(main())
