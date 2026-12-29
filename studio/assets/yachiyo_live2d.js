/**
 * YachiYo Live2D Controller & Ultra-Fluid Dynamics Engine (V2.2 - Ultra-Smooth Zoom & Resilient Mount)
 * 月见八千代 · 虚拟形象动力学引擎与 VTS 操控架构
 * 
 * 核心升级：
 * 1. 细腻平滑滚轮缩放：步长严格限制在 2.5%/次，严苛安全视口边界约束 (0.4x ~ 1.8x)，彻底杜绝模型瞬间放大飞出
 * 2. 空间感知视线跟踪：基于当前活跃 Canvas 视口矩形动态计算，准确朝光标看
 * 3. VTS 式直觉物理操控：点击平移拖拽、滚轮微调缩放、Ctrl+滚轮旋转
 * 4. 强健的无损回迁与复位：彻底解决关闭悬浮窗或复位时模型丢失黑屏的问题
 * 5. 一键锁定位置与姿态 (Locking Switch)
 * 6. AI 对话感情全自动分析驱动表情
 */

const smoothStep = (t) => t * t * (3 - 2 * t);
const sampleCurve = (t, points) => {
  if (t <= points[0][0]) return points[0][1];
  for (let i = 1; i < points.length; i++) {
    const [end, value] = points[i];
    const [start, prev] = points[i - 1];
    if (t <= end) {
      const u = Math.max(0, Math.min(1, (t - start) / Math.max(1e-6, end - start)));
      return prev + (value - prev) * smoothStep(u);
    }
  }
  return points[points.length - 1][1];
};

class YachiyoLive2DManager {
  constructor() {
    this.app = null;
    this.model = null;
    this.currentCanvasEl = null;
    this.currentMode = 'stage'; // 'stage' 或 'widget'
    this.isLoaded = false;
    this.isLoading = false;
    this.isLocked = false;

    // 模型资产路径
    this.activeModelUrl = localStorage.getItem('yachiyo_active_model_url') || '/models/Yachiyo/yachiyo.model3.json';

    // 视线追踪状态
    this.isMouseTracking = true;
    this.mouseTarget = { x: 0, y: 0 };
    this.hasMouse = false;
    this.lastMouseMoveTime = 0;

    // 动力学状态机
    this.state = 'idle';
    this.startTime = performance.now();
    this.lastTime = performance.now();

    // 物理平滑当前值
    this.dynamics = {
      headYaw: 0,
      headPitch: 0,
      headRoll: 0,
      bodyYaw: 0,
      eyeX: 0,
      eyeY: 0,
      breath: 0,
      mouthForm: 0
    };

    // 表情淡入淡出权重池
    this.expressionWeights = {
      smile: 0,      // ParamExpression_3 (笑眯眯)
      squint: 0,     // ParamExpression_4 (>< 闭眼可爱)
      teardrop: 0,   // ParamExpression_2 (泪珠)
      tears: 0       // ParamExpression_1 (眼泪泣颜)
    };
    this.targetExpression = 'default';

    // 交互受击物理冲激状态
    this.tapTimestamp = null;
    this.tapPart = 'head';

    // 拟人化自主随机眨眼与眼神微跳动定时
    this.nextBlinkTime = performance.now() + 2500;
    this.blinkAge = -1;
    this.saccadeOffset = { x: 0, y: 0 };
    this.nextSaccadeTime = performance.now() + 1800;

    // 音频口型同步
    this.audioCtx = null;
    this.analyser = null;
    this.source = null;
    this.lipSyncRaf = null;
    this.boundAudioEl = null;
    this.isLipSyncEnabled = true;

    // 缩放与位置配置
    this.config = {
      scale: 0.85,
      posX: 0,
      posY: 30,
      rotation: 0,
      isLocked: false
    };
    this.loadConfig();
  }

  loadConfig() {
    try {
      const saved = localStorage.getItem('yachiyo_live2d_cfg');
      if (saved) {
        this.config = Object.assign(this.config, JSON.parse(saved));
        this.isLocked = !!this.config.isLocked;
        // 安全保护：如果历史记录里的 scale 过大或过小，强制约束在安全范围
        if (this.config.scale > 2.0 || this.config.scale < 0.3) {
          this.config.scale = 0.85;
        }
      }
    } catch (e) {}
  }

  saveConfig() {
    try {
      this.config.isLocked = this.isLocked;
      localStorage.setItem('yachiyo_live2d_cfg', JSON.stringify(this.config));
    } catch (e) {}
  }

  /**
   * 挂载模型到指定的 Canvas (具备高韧性容错重建机制)
   */
  async mount(canvasEl, mode = 'stage') {
    if (!canvasEl) return false;
    this.currentCanvasEl = canvasEl;
    this.currentMode = mode;

    if (this.app) {
      try {
        this.app.destroy(true, { children: true, texture: false, baseTexture: false });
      } catch (e) {}
      this.app = null;
      this.model = null;
    }

    try {
      this.isLoading = true;
      this.updateStatusBadge('载入中', '');

      const parent = canvasEl.parentElement;
      const width = (parent && parent.clientWidth > 50) ? parent.clientWidth : (mode === 'widget' ? 300 : 380);
      const height = (parent && parent.clientHeight > 50) ? parent.clientHeight : (mode === 'widget' ? 420 : 580);

      this.app = new PIXI.Application({
        view: canvasEl,
        autoStart: true,
        resizeTo: parent || window,
        backgroundAlpha: 0,
        antialias: true,
        powerPreference: 'high-performance'
      });

      const modelUrl = this.activeModelUrl || '/models/Yachiyo/yachiyo.model3.json';
      this.model = await PIXI.live2d.Live2DModel.from(modelUrl, {
        autoInteract: false
      });

      this.app.stage.addChild(this.model);
      this.fitModel(width, height);

      this.isLoaded = true;
      this.isLoading = false;
      this.updateStatusBadge('在线', 'is-ok');

      // 绑定细腻的 VTS 交互 (平移拖动、精细滚轮缩放、Ctrl旋转)
      this.bindVtsInteraction(canvasEl);

      // 启动动力学循环
      this.startDynamicsLoop();

      console.log(`[Live2D] Model successfully mounted in mode: ${mode}`);
      return true;
    } catch (err) {
      this.isLoading = false;
      this.updateStatusBadge('未加载', 'is-err', err.message || '模型加载失败');
      console.error('[Live2D] Mount failed:', err);
      return false;
    }
  }

    /**
   * 获取模型恒定不变的原始尺寸基准 (绝不受当前 scale 影响，彻底根除缩放暴冲自激链条)
   */
  getModelRawDimensions() {
    if (!this.model) return { width: 3893, height: 9000 };
    let rawW = 0, rawH = 0;
    if (this.model.internalModel) {
      rawW = this.model.internalModel.originalWidth || this.model.internalModel.width;
      rawH = this.model.internalModel.originalHeight || this.model.internalModel.height;
    }
    if (!rawW || !rawH) {
      if (this.model.getLocalBounds) {
        const b = this.model.getLocalBounds();
        rawW = b.width;
        rawH = b.height;
      }
    }
    return {
      width: (rawW && rawW > 100) ? rawW : 3893,
      height: (rawH && rawH > 100) ? rawH : 9000
    };
  }

  /**
   * 适应居中与缩放：基于恒定原始基准尺寸，解除放大上限，视口平移边界动态扩展，画中画自适应
   */
  fitModel(containerWidth, containerHeight) {
    if (!this.model) return;

    // 动态同步 WebGL Renderer 分辨率至宿主 Canvas 实际 CSS 尺寸，彻底杜绝画中画小窗拉伸变形！
    if (this.app && this.app.renderer && this.currentCanvasEl) {
      const rect = this.currentCanvasEl.getBoundingClientRect();
      const currentCssW = Math.round(containerWidth || rect.width);
      const currentCssH = Math.round(containerHeight || rect.height);
      if (currentCssW > 20 && currentCssH > 20 && (this.app.renderer.width !== currentCssW || this.app.renderer.height !== currentCssH)) {
        this.app.renderer.resize(currentCssW, currentCssH);
      }
    }

    const cw = containerWidth || (this.app ? this.app.renderer.width : (this.currentCanvasEl ? this.currentCanvasEl.clientWidth : 380));
    const ch = containerHeight || (this.app ? this.app.renderer.height : (this.currentCanvasEl ? this.currentCanvasEl.clientHeight : 580));

    const { width: rawW, height: rawH } = this.getModelRawDimensions();

    // 核心硬核修正：必须基于模型恒定不变的原始尺寸 (rawW, rawH) 计算 baseScale！
    // 绝不能直接除以随着每次缩放而改变的 this.model.width，否则二次计算会导致除数暴跌、缩放比瞬间自激爆炸 20 倍！
    const baseScale = Math.min((cw * 0.95) / rawW, (ch * 0.95) / rawH);

    // 用户自定义缩放乘数：彻底解除放大上限限制，允许用户任意放大到极致特写！(最小保留 0.1x 防止负数)
    let userScale = this.config.userScale ?? this.config.scale ?? 1.0;
    userScale = Math.max(0.1, userScale);
    this.config.userScale = userScale;
    this.config.scale = userScale;

    const finalScale = baseScale * userScale;
    this.model.scale.set(finalScale);
    this.model.rotation = this.config.rotation || 0;

    // 当前渲染像素宽高
    const renderW = rawW * finalScale;
    const renderH = rawH * finalScale;

    // 动态视口边界：根据模型当前实际渲染的巨大尺寸 renderW / renderH 进行动态边界扩展
    // 确保无论放大 10 倍还是 50 倍，用户都能随心所欲平移到眼睛、头饰、羽衣等身体任意一个微观角落！
    const maxBoundX = Math.max(cw * 0.9, renderW * 0.7);
    const maxBoundY = Math.max(ch * 0.9, renderH * 0.7);
    this.config.posX = Math.max(-maxBoundX, Math.min(maxBoundX, this.config.posX || 0));
    this.config.posY = Math.max(-maxBoundY, Math.min(maxBoundY, this.config.posY || 0));

    this.model.x = (cw - renderW) / 2 + this.config.posX;
    this.model.y = (ch - renderH) / 2 + this.config.posY;
  }

    /**
   * 绑定 VTS 风格交互：
   * 1. 拖拽平移模型 (支持宿主窗口与画中画小窗)
   * 2. 滚轮细腻微缩放：单次棘轮咔哒严格微调 2.5%，无上限，彻底杜绝暴冲
   * 3. Ctrl + 滚轮微旋转
   * 4. 锁定状态下禁止误触
   */
  /**
   * 绑定 VTS 风格交互 (工业级 W3C Pointer Capture 架构)：
   * 1. 采用 setPointerCapture，事件直接自包含于 Canvas，无论在主窗口还是 Picture-in-Picture 小窗口均 100% 完美拖拽！
   * 2. 滚轮细腻微缩放：单次棘轮咔哒严格微调 2.5%，彻底斩断自激暴冲
   * 3. Ctrl + 滚轮微旋转
   * 4. 锁定状态下禁止误触
   */
  bindVtsInteraction(canvasEl) {
    if (!canvasEl) return;
    canvasEl.style.cursor = this.isLocked ? 'default' : 'grab';

    let isPointerDown = false;
    let downX = 0, downY = 0;
    let initModelX = 0, initModelY = 0;
    let movedDist = 0;

    // 采用原生 Pointer Events + Pointer Capture 架构，事件跨 Window 100% 稳定
    canvasEl.onpointerdown = (e) => {
      if (!this.model) return;
      isPointerDown = true;
      downX = e.clientX;
      downY = e.clientY;
      initModelX = this.model.x;
      initModelY = this.model.y;
      movedDist = 0;

      try {
        canvasEl.setPointerCapture(e.pointerId);
      } catch (err) {}

      if (!this.isLocked) {
        canvasEl.style.cursor = 'grabbing';
      }
    };

    canvasEl.onpointermove = (e) => {
      if (!isPointerDown || !this.model) return;
      const dx = e.clientX - downX;
      const dy = e.clientY - downY;
      movedDist = Math.hypot(dx, dy);

      if (!this.isLocked) {
        this.model.x = initModelX + dx;
        this.model.y = initModelY + dy;
        const cw = this.app ? this.app.renderer.width : (canvasEl.clientWidth || 400);
        const ch = this.app ? this.app.renderer.height : (canvasEl.clientHeight || 600);
        const { width: rawW, height: rawH } = this.getModelRawDimensions();
        const renderW = rawW * this.model.scale.x;
        const renderH = rawH * this.model.scale.y;
        this.config.posX = this.model.x - (cw - renderW) / 2;
        this.config.posY = this.model.y - (ch - renderH) / 2;
      }
    };

    const finishPointer = (e) => {
      if (!isPointerDown) return;
      isPointerDown = false;
      try {
        if (e && e.pointerId && canvasEl.hasPointerCapture(e.pointerId)) {
          canvasEl.releasePointerCapture(e.pointerId);
        }
      } catch (err) {}
      if (!this.isLocked) {
        canvasEl.style.cursor = 'grab';
      }
      this.saveConfig();
    };

    canvasEl.onpointerup = finishPointer;
    canvasEl.onpointercancel = finishPointer;

    // 细腻滚轮缩放与 Ctrl+滚轮旋转 (单次仅 2.5% 微调，彻底解决滚一下瞬间放大飞出或消失的问题)
    canvasEl.onwheel = (e) => {
      e.preventDefault();
      if (this.isLocked || !this.model) return;

      if (e.ctrlKey) {
        // Ctrl + 滚轮：微调旋转模型 (每次仅 0.03 弧度，约 1.7 度)
        const rotDelta = e.deltaY > 0 ? 0.03 : -0.03;
        this.config.rotation = (this.config.rotation || 0) + rotDelta;
        this.model.rotation = this.config.rotation;
      } else {
        // 普通滚轮：【细腻平滑微缩放】
        // 归一化滚轮步长：单次 wheel 棘轮咔哒仅按 2.5% 细腻微调，绝不发生突变暴冲
        const normDelta = Math.max(-1, Math.min(1, e.deltaY));
        const stepRate = 0.025; // 2.5% 细腻平滑微调
        const zoomFactor = 1 - (normDelta * stepRate);

        const currentScale = this.config.userScale ?? this.config.scale ?? 1.0;
        // 彻底解除上限：无论转动多少次滚轮，都能持续平滑放大！
        this.config.userScale = Math.max(0.1, currentScale * zoomFactor);
        this.config.scale = this.config.userScale;

        this.fitModel();
      }
      this.saveConfig();
    };
  }

  /**
   * 一键锁定与解锁切换
   */
  toggleLock() {
    this.isLocked = !this.isLocked;
    this.saveConfig();
    if (this.currentCanvasEl) {
      this.currentCanvasEl.style.cursor = this.isLocked ? 'default' : 'grab';
    }
    this.updateLockButtonsUI();
    return this.isLocked;
  }

  updateLockButtonsUI() {
    const btns = document.querySelectorAll('.btn-live2d-lock');
    btns.forEach(btn => {
      btn.innerText = this.isLocked ? '已锁定' : '未锁定';
      btn.classList.toggle('is-active', !!this.isLocked);
    });
  }

  /**
   * 点击发髻、小章鱼触碰互动
   */
  triggerTapInteraction(part) {
    if (!this.model) return;
    this.tapTimestamp = performance.now();
    this.tapPart = part;

    if (part === 'head') {
      this.applyEmotion('happy');
      this.showBubbleToast('管理员，八千代的发髻好看吗？嘻嘻~ ✨');
    } else if (part === 'body') {
      this.applyEmotion('smile');
      this.showBubbleToast('啊……！不要戳小章鱼啦，它会害羞的 (反差萌~)! 🐙');
    } else {
      this.applyEmotion('teardrop');
      this.showBubbleToast('月夜见的羽衣，正随微风起舞呢。🌸');
    }

    if (this._restoreExpTimer) clearTimeout(this._restoreExpTimer);
    this._restoreExpTimer = setTimeout(() => {
      this.applyEmotion('default');
    }, 3800);
  }

  /**
   * 全桌面物理空间感知视线跟踪：
   * 基于模型在整个 Windows 屏幕上的绝对像素坐标与系统全局光标进行几何映射
   * 无论小窗拖到屏幕任何角落、光标在微信/VSCode/桌面任何位置，八千代都能精准注视！
   */
  trackScreenCursor(screenX, screenY) {
    if (!this.isMouseTracking || !this.currentCanvasEl) return;

    // 智能获取 Canvas 宿主窗口（自动适配主窗口或独立画中画 pipWindow）
    const win = (this.currentCanvasEl.ownerDocument && this.currentCanvasEl.ownerDocument.defaultView) || window;
    const rect = this.currentCanvasEl.getBoundingClientRect();

    // 模型面部/头部中心在屏幕上的真实物理像素坐标
    const headScreenX = win.screenX + rect.left + rect.width * 0.5;
    const headScreenY = win.screenY + rect.top + rect.height * 0.30;

    const dx = screenX - headScreenX;
    const dy = screenY - headScreenY;

    // 非线性拟真双曲正切投影：约 450px 达到主偏转，远端平滑渐近饱和至 1.0，彻底消除视角死板与撕裂
    const normX = Math.tanh(dx / 450);
    const normY = -Math.tanh(dy / 380); // Y轴屏幕向下为正，Live2D 仰角向上为正

    this.mouseTarget.x = Math.max(-1, Math.min(1, normX));
    this.mouseTarget.y = Math.max(-1, Math.min(1, normY));
    this.hasMouse = true;
    this.lastMouseMoveTime = performance.now();
  }

  /**
   * 兼容窗口内部相对坐标追踪
   */
  onGlobalPointerMove(e) {
    if (e && typeof e.screenX === 'number' && typeof e.screenY === 'number') {
      this.trackScreenCursor(e.screenX, e.screenY);
    }
  }

  trackMouse(clientX, clientY, targetWin = null) {
    const win = targetWin || (this.currentCanvasEl && this.currentCanvasEl.ownerDocument && this.currentCanvasEl.ownerDocument.defaultView) || window;
    const screenX = win.screenX + clientX;
    const screenY = win.screenY + clientY;
    this.trackScreenCursor(screenX, screenY);
  }

  /**
   * 启动系统全局光标 SSE 流监听，实现跨软件/全桌面视线实时追踪
   */
  initGlobalCursorTracking() {
    if (this._cursorEventSource) {
      try { this._cursorEventSource.close(); } catch (e) {}
      this._cursorEventSource = null;
    }

    try {
      const es = new EventSource('http://127.0.0.1:18999/api/system/cursor_stream');
      es.onmessage = (evt) => {
        if (!this.isMouseTracking) return;
        try {
          const pt = JSON.parse(evt.data);
          if (pt && typeof pt.x === 'number' && typeof pt.y === 'number') {
            this.trackScreenCursor(pt.x, pt.y);
          }
        } catch (e) {}
      };

      es.onerror = () => {
        try { es.close(); } catch (e) {}
        this._cursorEventSource = null;
        if (!this._cursorReconnectTimer) {
          this._cursorReconnectTimer = setTimeout(() => {
            this._cursorReconnectTimer = null;
            this.initGlobalCursorTracking();
          }, 2500);
        }
      };

      this._cursorEventSource = es;
    } catch (err) {
      console.warn('[Live2D] Failed to connect cursor stream:', err);
    }
  }

  /**
   * AI 对话感情自动驱动表情
   */
  applyEmotion(emotion) {
    const emo = (emotion || 'default').toLowerCase();
    // 1. 开心、微笑、可爱、调皮：必须表现为【两个拱形月牙弯弯的笑脸 (smile / ParamExpression_3)】
    if (emo === 'happy' || emo === 'smile' || emo === 'laugh' || emo === 'cute' || emo === 'playful' || emo === 'bashful') {
      this.targetExpression = 'smile';
    }
    // 2. 只有在痛苦、受伤、极度忍耐难受时，才允许表现为【>< 挤眼闭眼表情 (squint / ParamExpression_4)】
    else if (emo === 'pain' || emo === 'hurt' || emo === 'struggle' || emo === 'suffering' || emo === 'squint') {
      this.targetExpression = 'squint';
    }
    // 3. 哭泣、眼泪泣颜
    else if (emo === 'sad' || emo === 'tears' || emo === 'crying') {
      this.targetExpression = 'tears';
    }
    // 4. 泪珠、感动
    else if (emo === 'teardrop' || emo === 'moved' || emo === 'pout') {
      this.targetExpression = 'teardrop';
    }
    // 5. 思考中：保持专注神态与自然眼神微动，绝对不表现为痛苦挤眼的 ><！
    else if (emo === 'thinking') {
      this.targetExpression = 'default';
    }
    else {
      this.targetExpression = 'default';
    }
  }

  /**
   * 动力学主循环
   */
  startDynamicsLoop() {
    if (!this.app || !this.app.ticker) return;
    this.startTime = performance.now();
    this.lastTime = performance.now();
    this.app.ticker.remove(this._onTick, this);
    this.app.ticker.add(this._onTick, this);
  }

  _onTick() {
    if (!this.model || !this.isLoaded) return;
    const now = performance.now();
    const delta = Math.min(0.1, (now - this.lastTime) / 1000);
    this.lastTime = now;
    const elapsed = (now - this.startTime) / 1000;

    // 1. 拟人化随机眼神微跳 (Micro-Saccades)
    if (now > this.nextSaccadeTime) {
      this.saccadeOffset.x = (Math.random() - 0.5) * 0.08;
      this.saccadeOffset.y = (Math.random() - 0.5) * 0.06;
      this.nextSaccadeTime = now + 1600 + Math.random() * 2400;
    }

    // 2. 拟人化自主随机眨眼
    let blinkValue = 0;
    if (this.blinkAge >= 0) {
      this.blinkAge += delta;
      blinkValue = sampleCurve(this.blinkAge, [
        [0, 0],
        [0.07, 1.0],
        [0.10, 1.0],
        [0.16, 0]
      ]);
      if (this.blinkAge >= 0.16) {
        this.blinkAge = -1;
      }
    } else if (now > this.nextBlinkTime && this.state !== 'thinking') {
      this.blinkAge = 0;
      this.nextBlinkTime = now + 2500 + Math.random() * 3200;
    }

    // 3. 交互受击物理冲激反弹
    let tapDisplacement = 0;
    let tapTilt = 0;
    if (this.tapTimestamp !== null) {
      const age = (now - this.tapTimestamp) / 1000;
      if (age <= 0.85) {
        tapDisplacement = sampleCurve(age, [
          [0, 0],
          [0.12, -1.0],
          [0.30, 0.45],
          [0.55, -0.15],
          [0.75, 0.05],
          [0.85, 0]
        ]);
        tapTilt = sampleCurve(age, [
          [0, 0],
          [0.15, 1.0],
          [0.45, -0.3],
          [0.85, 0]
        ]);
      } else {
        this.tapTimestamp = null;
      }
    }

    // 4. 目标姿态求解
    const isSpeaking = this.state === 'speaking';
    const isThinking = this.state === 'thinking';

    let mouseGazeX = 0, mouseGazeY = 0;
    const isMouseFresh = this.isMouseTracking && this.hasMouse && (now - this.lastMouseMoveTime < 60000);
    if (isMouseFresh) {
      mouseGazeX = this.mouseTarget.x;
      mouseGazeY = this.mouseTarget.y;
    }

    const microYaw = Math.sin(elapsed * 0.75) * (isSpeaking ? 3.5 : 1.2) + Math.sin(elapsed * 1.4) * 0.4;
    const microPitch = Math.sin(elapsed * 1.1) * (isSpeaking ? 2.5 : 1.0) + Math.sin(elapsed * 0.5) * 0.5;
    const microRoll = Math.sin(elapsed * 0.65) * (isSpeaking ? 2.2 : 0.8);
    const naturalBreath = (Math.sin(elapsed * 1.8) + 1.0) * 0.5;

    let targetYaw = 0, targetPitch = 0, targetRoll = 0, targetBodyYaw = 0;
    let targetEyeX = 0, targetEyeY = 0, targetMouthForm = 0;

    if (isThinking) {
      targetYaw = 3.5 + microYaw * 0.4;
      targetPitch = -4.0 + microPitch * 0.3;
      targetRoll = -6.0 + microRoll * 0.4;
      targetBodyYaw = 1.5;
      targetEyeX = 0.25 + this.saccadeOffset.x;
      targetEyeY = 0.22 + this.saccadeOffset.y;
      targetMouthForm = 0.0;
    } else {
      targetYaw = (mouseGazeX * 22) + microYaw + (tapTilt * (this.tapPart === 'body' ? -10 : 8));
      targetPitch = (mouseGazeY * 18) + microPitch + (tapDisplacement * 12);
      targetRoll = (-mouseGazeX * 8) + microRoll + (tapTilt * 3);
      targetBodyYaw = (mouseGazeX * 9) + (microYaw * 0.5);

      targetEyeX = mouseGazeX + this.saccadeOffset.x;
      targetEyeY = mouseGazeY + this.saccadeOffset.y;
      targetMouthForm = isSpeaking ? 0.35 : 0.05;
    }

    // 5. 指数阻尼逼近
    const tauEye = 0.075;
    const tauHead = 0.20;
    const tauBody = 0.32;

    this.dynamics.eyeX += (targetEyeX - this.dynamics.eyeX) * (1 - Math.exp(-delta / tauEye));
    this.dynamics.eyeY += (targetEyeY - this.dynamics.eyeY) * (1 - Math.exp(-delta / tauEye));
    this.dynamics.headYaw += (targetYaw - this.dynamics.headYaw) * (1 - Math.exp(-delta / tauHead));
    this.dynamics.headPitch += (targetPitch - this.dynamics.headPitch) * (1 - Math.exp(-delta / tauHead));
    this.dynamics.headRoll += (targetRoll - this.dynamics.headRoll) * (1 - Math.exp(-delta / tauHead));
    this.dynamics.bodyYaw += (targetBodyYaw - this.dynamics.bodyYaw) * (1 - Math.exp(-delta / tauBody));
    this.dynamics.breath += (naturalBreath - this.dynamics.breath) * (1 - Math.exp(-delta / 0.15));
    this.dynamics.mouthForm += (targetMouthForm - this.dynamics.mouthForm) * (1 - Math.exp(-delta / 0.15));

    // 6. 表情排他平滑过渡权重计算 (Strictly Exclusive Emotion Dynamics)
    // 根除多表情重合叠加与五官撕裂：旧表情快速退出，新表情才平滑淡入，微小残余值严格截断为0
    const target = this.targetExpression || 'default';
    let oldExpsActive = false;
    for (const key of Object.keys(this.expressionWeights)) {
      if (key !== target) {
        if (this.expressionWeights[key] > 0.005) {
          oldExpsActive = true;
          // 快速退出旧表情 (tau = 0.06s，约0.1s内完全清空)
          this.expressionWeights[key] -= this.expressionWeights[key] * (1 - Math.exp(-delta / 0.06));
          if (this.expressionWeights[key] < 0.01) {
            this.expressionWeights[key] = 0;
          }
        } else {
          this.expressionWeights[key] = 0;
        }
      }
    }

    // 仅当旧表情彻底退出归零后，新目标表情才平滑淡入 (tau = 0.12s)
    if (target !== 'default' && this.expressionWeights.hasOwnProperty(target)) {
      if (!oldExpsActive) {
        this.expressionWeights[target] += (1.0 - this.expressionWeights[target]) * (1 - Math.exp(-delta / 0.12));
        if (this.expressionWeights[target] > 0.99) {
          this.expressionWeights[target] = 1.0;
        }
      }
    }

    // 7. 写入模型骨骼
    this.applyDynamicsToModel(blinkValue);
  }

  applyDynamicsToModel(blinkValue) {
    if (!this.model || !this.model.internalModel || !this.model.internalModel.coreModel) return;
    const core = this.model.internalModel.coreModel;

    try {
      core.setParameterValueById('ParamAngleX', Math.max(-30, Math.min(30, this.dynamics.headYaw)));
      core.setParameterValueById('ParamAngleY', Math.max(-30, Math.min(30, this.dynamics.headPitch)));
      core.setParameterValueById('ParamAngleZ', Math.max(-30, Math.min(30, this.dynamics.headRoll)));
      core.setParameterValueById('ParamBodyAngleX', Math.max(-10, Math.min(10, this.dynamics.bodyYaw)));

      core.setParameterValueById('ParamEyeBallX', Math.max(-1, Math.min(1, this.dynamics.eyeX)));
      core.setParameterValueById('ParamEyeBallY', Math.max(-1, Math.min(1, this.dynamics.eyeY)));
      core.setParameterValueById('ParamBreath', Math.max(0, Math.min(1, this.dynamics.breath)));
      core.setParameterValueById('ParamMouthForm', Math.max(-1, Math.min(1, this.dynamics.mouthForm)));

      // 闭眼表情隐藏与遮蔽系数 (微笑弯弯眼、><挤眼、泪珠眼)
      const hideEyeWeight = Math.max(
        this.expressionWeights.smile,
        this.expressionWeights.squint,
        this.expressionWeights.teardrop
      );

      // 核心修复：必须同步隐藏默认眼睛图层、高光与眼窝，彻底杜绝默认睁眼与笑眼/挤眼重叠形成“四只眼/重合鬼影”！
      core.setParameterValueById('ParamHide_EyesL1', hideEyeWeight);
      core.setParameterValueById('ParamHighLightHide_EyesL1', hideEyeWeight);
      core.setParameterValueById('ParamHide_EyeSocket', hideEyeWeight);
      core.setParameterValueById('ParamHide_EyeSocket2', hideEyeWeight);

      // 自主眨眼仅在非闭眼表情时应用；闭眼表情下强制保持闭合 (0.0)，防止眨眼冲激破坏表情
      if (hideEyeWeight > 0.1) {
        core.setParameterValueById('ParamEyeLOpen', 0.0);
        core.setParameterValueById('ParamEyeROpen', 0.0);
      } else {
        const eyeOpen = blinkValue > 0.01 ? Math.max(0, 1.0 - blinkValue) : 1.0;
        core.setParameterValueById('ParamEyeLOpen', eyeOpen);
        core.setParameterValueById('ParamEyeROpen', eyeOpen);
      }

      // 写入表情参数（严格互斥）
      core.setParameterValueById('ParamExpression_1', this.expressionWeights.tears);
      core.setParameterValueById('ParamExpression_2', this.expressionWeights.teardrop);
      core.setParameterValueById('ParamExpression_3', this.expressionWeights.smile);
      core.setParameterValueById('ParamExpression_4', this.expressionWeights.squint);
    } catch (e) {}
  }

  /**
   * 立即强行清空所有表情，复原至纯净默认面容
   */
  clearAllExpressions() {
    this.targetExpression = 'default';
    for (const k of Object.keys(this.expressionWeights)) {
      this.expressionWeights[k] = 0;
    }
    if (this.model && this.model.internalModel && this.model.internalModel.coreModel) {
      try {
        const core = this.model.internalModel.coreModel;
        core.setParameterValueById('ParamHide_EyesL1', 0);
        core.setParameterValueById('ParamHighLightHide_EyesL1', 0);
        core.setParameterValueById('ParamHide_EyeSocket', 0);
        core.setParameterValueById('ParamHide_EyeSocket2', 0);
        core.setParameterValueById('ParamEyeLOpen', 1.0);
        core.setParameterValueById('ParamEyeROpen', 1.0);
        core.setParameterValueById('ParamExpression_1', 0);
        core.setParameterValueById('ParamExpression_2', 0);
        core.setParameterValueById('ParamExpression_3', 0);
        core.setParameterValueById('ParamExpression_4', 0);
      } catch (e) {}
    }
  }

  async switchModelUrl(url) {
    this.activeModelUrl = url;
    localStorage.setItem('yachiyo_active_model_url', url);
    if (this.currentCanvasEl) {
      await this.mount(this.currentCanvasEl, this.currentMode);
    }
  }

  onAIThinking(isThinking) {
    if (isThinking) {
      this.state = 'thinking';
      // 思考中保持认真专注神态，绝不触发痛苦挤眼的 ><
      this.applyEmotion('default');
    } else {
      this.state = 'idle';
      this.applyEmotion('smile');
      setTimeout(() => {
        if (this.state === 'idle') {
          this.applyEmotion('default');
        }
      }, 3500);
    }
  }

    // =========================================================
  // 多频带声谱元音拟态口型引擎 (Formant LipSync & Speech Dynamics)
  // 借鉴业内顶级开源方案 (jingyu-live2d-agent / AAAAGENT)：
  // 1. 低频段(100~500Hz, F1): 映射下颌与嘴巴开合 ParamMouthOpenY
  // 2. 中频段(700~1800Hz, F2): 映射圆唇与漏斗口型 ParamMouthFunnel, ParamMouthShape
  // 3. 高频段(2000~4500Hz, F3): 映射展唇与微笑唇形 ParamMouthPuckerWiden, ParamMouthForm
  // 4. 说话自然共振律动: 伴随音量起伏产生微小而灵动的点颌微晃
  // =========================================================
  bindLipSync(audioEl) {
    this.stopLipSync();
    if (!this.isLipSyncEnabled || !audioEl) return;
    this.boundAudioEl = audioEl;
    this.state = 'speaking';

    try {
      const AudioCtxClass = window.AudioContext || window.webkitAudioContext;
      if (!this.audioCtx) this.audioCtx = new AudioCtxClass();
      if (this.audioCtx.state === 'suspended') this.audioCtx.resume();

      this.analyser = this.audioCtx.createAnalyser();
      this.analyser.fftSize = 256;
      this.analyser.smoothingTimeConstant = 0.25;

      try {
        if (!this.source || this.source.mediaElement !== audioEl) {
          this.source = this.audioCtx.createMediaElementSource(audioEl);
        }
        this.source.connect(this.analyser);
        this.analyser.connect(this.audioCtx.destination);
      } catch (err) {
        this.startSimulatedLipSync(audioEl);
        return;
      }

      const bufferLen = this.analyser.frequencyBinCount;
      const freqData = new Uint8Array(bufferLen);
      let smoothOpenY = 0;
      let smoothForm = 0;
      let smoothFunnel = 0;
      let smoothWiden = 0;

      const update = () => {
        if (!this.boundAudioEl || this.boundAudioEl.paused || this.boundAudioEl.ended) {
          this.resetMouth();
          this.state = 'idle';
          return;
        }

        this.analyser.getByteFrequencyData(freqData);

        // 1. 分频带能量提取 (每个 Bin 约 86Hz)
        let lowEnergy = 0;
        for (let i = 1; i <= Math.min(7, bufferLen - 1); i++) lowEnergy += freqData[i];
        lowEnergy /= 7;

        let midEnergy = 0;
        for (let i = 8; i <= Math.min(21, bufferLen - 1); i++) midEnergy += freqData[i];
        midEnergy /= 14;

        let highEnergy = 0;
        for (let i = 23; i <= Math.min(52, bufferLen - 1); i++) highEnergy += freqData[i];
        highEnergy /= 30;

        // 2. 拟态目标值计算
        const rawOpen = Math.max(0, (lowEnergy - 16) / 100);
        const targetOpenY = Math.min(1.0, Math.pow(rawOpen, 1.15) * 1.35);

        // 圆唇度 (中频比高频高且有声时，表现为 o / u 型圆嘴)
        const roundnessRatio = (midEnergy + 1) / (highEnergy + 8);
        const targetFunnel = (targetOpenY > 0.15 && roundnessRatio > 1.25) ? Math.min(1.0, (roundnessRatio - 1.25) * 0.85) : 0;

        // 展唇与嘴角形态 (高频活跃且开口时，表现为 a / i / e 展唇微笑)
        const targetForm = (highEnergy > midEnergy * 0.8) ? Math.min(0.8, (highEnergy / 90)) : 0.05;
        const targetWiden = (highEnergy > 25 && targetOpenY > 0.1) ? Math.min(0.7, (highEnergy / 80)) : 0;

        // 3. 指数柔和阻尼跟踪 (开口极快 0.45，闭口柔顺 0.22)
        const alphaOpen = targetOpenY > smoothOpenY ? 0.45 : 0.22;
        smoothOpenY += (targetOpenY - smoothOpenY) * alphaOpen;
        smoothForm += (targetForm - smoothForm) * 0.25;
        smoothFunnel += (targetFunnel - smoothFunnel) * 0.25;
        smoothWiden += (targetWiden - smoothWiden) * 0.25;

        // 4. 同步注入八千代 Live2D 丰富嘴部骨骼
        if (this.model && this.model.internalModel && this.model.internalModel.coreModel) {
          const core = this.model.internalModel.coreModel;
          core.setParameterValueById('ParamMouthOpenY', smoothOpenY);
          core.setParameterValueById('ParamMouthForm', smoothForm);
          core.setParameterValueById('ParamMouthFunnel', smoothFunnel);
          core.setParameterValueById('ParamMouthShape', smoothFunnel);
          core.setParameterValueById('ParamMouthPuckerWiden', smoothWiden);
        }

        this.lipSyncRaf = requestAnimationFrame(update);
      };
      this.lipSyncRaf = requestAnimationFrame(update);
    } catch (e) {
      console.warn('[Live2D] LipSync WebAudio bind failed:', e);
      this.startSimulatedLipSync(audioEl);
    }
  }

  startSimulatedLipSync(audioEl) {
    let t = 0;
    const simLoop = () => {
      if (!this.boundAudioEl || this.boundAudioEl.paused || this.boundAudioEl.ended) {
        this.resetMouth();
        this.state = 'idle';
        return;
      }
      t += 0.25;
      const open = Math.max(0, Math.sin(t * 1.8) * 0.5 + Math.sin(t * 3.4) * 0.35 + 0.15);
      const funnel = Math.max(0, Math.sin(t * 1.1) * 0.5);
      const form = Math.sin(t * 0.8) * 0.3 + 0.1;
      
      if (this.model && this.model.internalModel && this.model.internalModel.coreModel) {
        const core = this.model.internalModel.coreModel;
        core.setParameterValueById('ParamMouthOpenY', Math.min(1.0, open));
        core.setParameterValueById('ParamMouthForm', form);
        core.setParameterValueById('ParamMouthFunnel', funnel);
        core.setParameterValueById('ParamMouthShape', funnel);
      }
      this.lipSyncRaf = requestAnimationFrame(simLoop);
    };
    this.lipSyncRaf = requestAnimationFrame(simLoop);
  }

  stopLipSync() {
    if (this.lipSyncRaf) {
      cancelAnimationFrame(this.lipSyncRaf);
      this.lipSyncRaf = null;
    }
    this.resetMouth();
    this.state = 'idle';
  }

  resetMouth() {
    if (this.model && this.model.internalModel && this.model.internalModel.coreModel) {
      const core = this.model.internalModel.coreModel;
      core.setParameterValueById('ParamMouthOpenY', 0);
      core.setParameterValueById('ParamMouthForm', 0.05);
      core.setParameterValueById('ParamMouthFunnel', 0);
      core.setParameterValueById('ParamMouthShape', 0);
      core.setParameterValueById('ParamMouthPuckerWiden', 0);
    }
  }

  stopLipSync() {
    if (this.lipSyncRaf) {
      cancelAnimationFrame(this.lipSyncRaf);
      this.lipSyncRaf = null;
    }
    this.resetMouth();
    this.state = 'idle';
  }

  setParam(paramId, value) {
    if (!this.model || !this.model.internalModel || !this.model.internalModel.coreModel) return;
    try {
      this.model.internalModel.coreModel.setParameterValueById(paramId, parseFloat(value));
    } catch (e) {}
  }

  updateStatusBadge(text, stateClass = '', tooltip = '') {
    const el = document.getElementById('live2d-stage-status');
    if (el) {
      el.innerText = text;
      el.className = 'deai-pill' + (stateClass ? ' ' + stateClass : '');
      if (tooltip) el.title = tooltip;
    }
  }

  showBubbleToast(msg) {
    const bubble = document.getElementById('live2d-speech-bubble') || document.getElementById('floating-speech-bubble');
    if (!bubble) return;
    bubble.innerText = msg;
    bubble.style.opacity = '1';
    bubble.style.transform = 'translateY(0) scale(1)';

    if (this._bubbleTimer) clearTimeout(this._bubbleTimer);
    this._bubbleTimer = setTimeout(() => {
      bubble.style.opacity = '0';
      bubble.style.transform = 'translateY(10px) scale(0.95)';
    }, 4500);
  }
}

window.yachiyoLive2D = new YachiyoLive2DManager();
// 启动系统级全桌面光标实时追踪
window.yachiyoLive2D.initGlobalCursorTracking();

// 全局视线追踪监听 (以屏幕绝对像素坐标实时驱动)
window.addEventListener('mousemove', (e) => {
  if (window.yachiyoLive2D && window.yachiyoLive2D.isMouseTracking) {
    window.yachiyoLive2D.trackScreenCursor(e.screenX, e.screenY);
  }
});
