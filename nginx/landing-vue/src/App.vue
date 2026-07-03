<script setup>
import { computed, onMounted, onUnmounted, ref } from 'vue';
import heroImage from './assets/quantlabs-trading-hero.png';
import labImage from './assets/jetson-orin-private-ai-lab.png';
import logoImage from './assets/quantlabs-logo.svg';

const theme = ref('dark');
const menuOpen = ref(false);
const scrolled = ref(false);
const slide = ref(0);
const clock = ref('');
const btcPrice = ref(67842.35);
const nvdaPrice = ref(1126.98);

const navLinks = [
  ['polymarket', 'Polymarket'],
  ['stocks', 'Mercado accionario'],
  ['platform', 'Plataforma'],
  ['infra', 'Infraestructura'],
  ['packages', 'Paquetes']
];

const heroChips = ['Datos propios', 'Sin licencias por usuario', 'RAG privado', 'Agentes auditables', 'Polymarket + Stocks'];

const metrics = [
  ['100%', 'propiedad de tus datos'],
  ['$0', 'renta mensual por usuario'],
  ['24/7', 'agentes en tu red'],
  ['2', 'motores financieros core']
];

const steps = [
  ['01', 'Conecta datos', 'Documentos, bases de datos, PDFs, tickets, reportes y sistemas internos.', 'Conectores seguros, sin salir de tu red'],
  ['02', 'Crea memoria privada', 'Tu IA responde usando solo informacion autorizada.', 'RAG privado, on-premise'],
  ['03', 'Activa agentes', 'Agentes que leen, analizan, calculan, reportan y ejecutan flujos.', 'Especialistas por tarea y rol'],
  ['04', 'Audita decisiones', 'Logs, permisos, trazabilidad y reglas antes de automatizar.', 'Cada accion queda registrada']
];

const slides = [
  ['Slide 01', 'Lectura de mercado', 'Ventanas 5m/15m, precio objetivo, countdown y probabilidad local.', ['Cotizacion BTC/USD via Chainlink', 'Prediccion de cierre con modelo local', 'Countdown y precio a superar']],
  ['Slide 02', 'Order book', 'Bid/ask, liquidez, spread y costo de entrada.', ['Microestructura CLOB UP / DOWN', 'Profundidad y liquidez en tiempo real', 'Costo de entrada por lado']],
  ['Slide 03', 'Edge & Kelly', 'Calcula edge, Kelly full, Kelly 1/4 y tamano sugerido.', ['Edge contra el ask del lado elegido', 'Kelly full y fraccional', 'Tope de banca y stake maximo']],
  ['Slide 04', 'Decision auditada', 'Responde TRADE / NO TRADE con razones y JSON de auditoria.', ['Razones explicitas de NO TRADE', 'Artefacto JSON por decision', 'Trazabilidad por agente / herramienta']]
];

const platforms = [
  ['Polymarket', 'Mercados de prediccion', 'POLY'],
  ['Stocks & ETFs', 'Watchlists e indicadores', 'EQ'],
  ['PDFs / reportes', 'Contratos y documentos', 'DOC'],
  ['WhatsApp / tickets', 'Conversaciones y soporte', 'MSG'],
  ['Dashboards internos', 'Paneles y metricas', 'DASH'],
  ['Bases de datos', 'SQL, CSV y hojas de calculo', 'DATA']
];

const products = [
  ['Private RAG', 'Memoria privada con permisos, fuentes trazables y respuestas citadas.'],
  ['Market Engine', 'Lectura de mercados, order book, senales y sizing con reglas auditables.'],
  ['Ops Console', 'Panel para activar agentes, revisar logs, pausar automatizaciones y exportar evidencia.']
];

const packages = [
  ['Starter', 'IA privada para documentos y consultas internas.', ['RAG privado', 'Panel basico', 'Usuarios internos', 'Auditoria basica'], false],
  ['Finance Core', 'Agentes para analisis financiero y dashboards.', ['Polymarket Agent', 'Stock Watchlist', 'Modulo de riesgo', 'Audit logs'], true],
  ['Enterprise', 'Infraestructura privada completa y agentes a medida.', ['Integraciones internas', 'Permisos avanzados', 'Automatizaciones', 'Soporte dedicado'], false]
];

const watchlist = [
  ['AAPL', '195.42', '+0.71%', 'WAIT'],
  ['MSFT', '415.64', '+0.62%', 'WAIT'],
  ['NVDA', '1,126.98', '+2.35%', 'MOMENTUM'],
  ['AMZN', '187.36', '-0.18%', 'NO TRADE'],
  ['SPY', '530.27', '+0.22%', 'WAIT']
];

const activeSlide = computed(() => slides[slide.value]);
const formattedBtc = computed(() => btcPrice.value.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 }));
const formattedNvda = computed(() => nvdaPrice.value.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 }));

function go(id) {
  menuOpen.value = false;
  document.getElementById(id)?.scrollIntoView({ behavior: 'smooth', block: 'start' });
}

function toggleTheme() {
  theme.value = theme.value === 'dark' ? 'light' : 'dark';
  document.documentElement.dataset.theme = theme.value;
  localStorage.setItem('quantlabs-dashboard-theme', theme.value);
}

function nextSlide(delta) {
  slide.value = (slide.value + delta + slides.length) % slides.length;
}

function updateClock() {
  clock.value = new Date().toLocaleTimeString('en-GB', { hour12: false }) + ' ET';
}

let timer;
let marketTimer;
let scrollHandler;

onMounted(() => {
  theme.value = document.documentElement.dataset.theme || 'dark';
  scrollHandler = () => { scrolled.value = window.scrollY > 24; };
  window.addEventListener('scroll', scrollHandler, { passive: true });
  scrollHandler();
  updateClock();
  timer = window.setInterval(() => {
    updateClock();
    nextSlide(1);
  }, 6000);
  marketTimer = window.setInterval(() => {
    btcPrice.value = Math.max(66200, Math.min(68900, btcPrice.value + (Math.random() - 0.44) * 55));
    nvdaPrice.value = Math.max(1118, Math.min(1135, nvdaPrice.value + (Math.random() - 0.45) * 6));
  }, 1600);
});

onUnmounted(() => {
  if (scrollHandler) window.removeEventListener('scroll', scrollHandler);
  window.clearInterval(timer);
  window.clearInterval(marketTimer);
});
</script>

<template>
  <nav class="nav" :class="{ scrolled }">
    <div class="nav-inner">
      <a class="brand" href="#top" @click.prevent="go('top')">
        <img class="logo" :src="logoImage" alt="QuantLabs" />
        <span class="wm"><b>QuantLabs</b><span>AI Capital</span></span>
      </a>
      <div class="nav-links">
        <a v-for="[id, label] in navLinks" :key="id" :href="`#${id}`" @click.prevent="go(id)">{{ label }}</a>
      </div>
      <div class="nav-actions">
        <button class="icon-btn" type="button" @click="toggleTheme">{{ theme === 'dark' ? 'Modo noche' : 'Modo dia' }}</button>
        <a class="nav-ghost" href="/login">Entrar</a>
        <a class="btn btn-primary btn-sm" href="/dashboard/">Dashboard</a>
        <button class="hamburger" type="button" aria-label="Menu" @click="menuOpen = true">☰</button>
      </div>
    </div>
  </nav>

  <div class="mmenu" :class="{ open: menuOpen }" :aria-hidden="!menuOpen">
    <div class="mmenu-scrim" @click="menuOpen = false"></div>
    <div class="mmenu-panel">
      <div class="mhead">
        <span class="brand"><span class="wm"><b>QuantLabs</b></span></span>
        <button class="hamburger" style="display:flex" aria-label="Cerrar" @click="menuOpen = false">×</button>
      </div>
      <a v-for="[id, label] in navLinks" :key="id" class="mlink" :href="`#${id}`" @click.prevent="go(id)">{{ label }}</a>
      <a class="mlink" href="/login">Entrar</a>
      <div class="mcta">
        <button class="icon-btn" @click="toggleTheme">{{ theme === 'dark' ? 'Modo noche' : 'Modo dia' }}</button>
        <a class="btn btn-primary btn-md" href="/dashboard/">Abrir Dashboard</a>
      </div>
    </div>
  </div>

  <main>
    <section class="hero" id="top">
      <div class="hero-atmos" aria-hidden="true">
        <div class="aurora a1"></div>
        <div class="aurora a2"></div>
        <div class="aurora a3"></div>
        <div class="hero-vignette"></div>
        <div class="hero-floor"></div>
        <div class="hero-scanline"></div>
      </div>
      <div class="wrap">
        <div class="hero-grid">
          <div class="hero-copy">
            <div class="hero-badge"><span class="eq"><i></i><i></i><i></i><i></i></span> IA privada · on-premise · auditable</div>
            <h1>Tu IA privada para <span class="accent">operar, analizar y decidir</span> mejor.</h1>
            <p class="hero-sub">Agentes locales, RAG privado y dashboards financieros dentro de tu propia infraestructura. La nueva capa visual ya nace preparada para escalar todo quantlabs.site.</p>
            <div class="hero-cta">
              <a class="btn btn-primary btn-lg" href="mailto:info@quantlabs.site?subject=Demo%20QuantLabs%20AI%20Capital">Agendar demo</a>
              <a class="btn btn-ghost btn-lg" href="#packages" @click.prevent="go('packages')">Ver paquetes</a>
            </div>
            <a class="btn-link" href="/dashboard/" style="margin-top:18px">Explorar dashboard</a>
            <div class="chips">
              <span v-for="chip in heroChips" :key="chip" class="chip"><span class="tick">✓</span>{{ chip }}</span>
            </div>
          </div>

          <div class="hero-stage">
            <div class="term-stage">
              <div class="term-glow"></div>
              <div class="term-float tfa">
                <div class="tf-l">BTC Up · 5m</div>
                <div class="tf-v mono-up">76%</div>
                <div class="tf-s">ask 0.68 · edge +4.8%</div>
              </div>
              <div class="term-float tfb">
                <div class="tf-l">Private RAG</div>
                <div class="tf-v mono-pri">Active</div>
                <div class="tf-s">LLM local · on-prem</div>
              </div>
              <div class="terminal">
                <div class="term-head">
                  <div class="tl"><span class="d"></span> QuantLabs · Market Engine</div>
                  <div class="tr"><span class="pill live">LIVE</span><span class="clock">{{ clock }}</span></div>
                </div>
                <div class="term-ticker">
                  <div class="ticker-track">
                    <span v-for="item in ['BTC 67,842 +1.42%', 'ETH 3,548 +0.93%', 'NVDA 1,126.98 +2.35%', 'AAPL 195.42 +0.71%', 'SPY 530.27 +0.22%', 'SOL 168.20 +3.11%', 'BTC 67,842 +1.42%', 'ETH 3,548 +0.93%']" :key="item" class="tk"><b>{{ item.split(' ')[0] }}</b><span>{{ item.split(' ')[1] }}</span><span class="mono-up">{{ item.split(' ')[2] }}</span></span>
                  </div>
                </div>
                <div class="term-body">
                  <div class="term-chart">
                    <div class="tc-top">
                      <div>
                        <div class="sym">BTC/USD · Chainlink</div>
                        <div class="price">{{ formattedBtc }}<span class="car"></span></div>
                      </div>
                      <span class="pill up">▲ 1.42%</span>
                    </div>
                    <div class="tc-chips"><span class="tc-chip">1m</span><span class="tc-chip on">5m</span><span class="tc-chip">15m</span><span class="tc-chip">1h</span></div>
                    <div class="ql-chart">
                      <span v-for="n in 18" :key="n" :style="{ height: `${28 + ((n * 13) % 74)}%` }"></span>
                    </div>
                  </div>
                  <div class="term-side">
                    <div class="ts-card">
                      <div class="agent"><div class="ring">AI</div><div class="at"><b>AI Agent</b><span>RUNNING</span></div></div>
                    </div>
                    <div class="ts-card">
                      <div class="ts-h"><span class="lbl">Order Book · 5m</span></div>
                      <div class="ob2">
                        <div class="col up"><h6>UP</h6><div v-for="r in ['0.71 12.4k','0.70 9.8k','0.69 7.6k']" :key="r" class="r"><span class="b"></span><span class="px">{{ r.split(' ')[0] }}</span><span class="sz">{{ r.split(' ')[1] }}</span></div></div>
                        <div class="col dn"><h6>DOWN</h6><div v-for="r in ['0.33 10.4k','0.32 8.7k','0.31 7.1k']" :key="r" class="r"><span class="b"></span><span class="px">{{ r.split(' ')[0] }}</span><span class="sz">{{ r.split(' ')[1] }}</span></div></div>
                      </div>
                    </div>
                    <div class="ts-card">
                      <div class="risk-row"><div><div class="gv">12.5%</div><div class="gl">Kelly full</div></div><div class="no-trade"><span class="nd"></span> NO TRADE</div></div>
                    </div>
                  </div>
                </div>
                <div class="term-foot"><span class="sg ok">Risk Check</span><span class="sg ok">Audit ON</span><span class="sg">Kelly 1/4 · 3.1%</span><span class="sg warn">NVDA · WAIT</span></div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </section>

    <section class="metrics">
      <div class="wrap metric-grid">
        <div v-for="[value, label] in metrics" :key="label" class="metric">
          <div class="m-ic">QL</div>
          <div class="m-val">{{ value }}</div>
          <div class="m-lab">{{ label }}</div>
        </div>
      </div>
    </section>

    <section class="block" id="how">
      <div class="wrap">
        <div class="block-head">
          <p class="eyebrow">Como funciona</p>
          <h2 class="h-sec">De tus datos internos a agentes IA auditables.</h2>
        </div>
        <div class="steps">
          <article v-for="[num, title, body, reveal] in steps" :key="num" class="step">
            <span class="s-line"></span>
            <span class="s-num">{{ num }}</span>
            <div class="s-ic">{{ num }}</div>
            <h3>{{ title }}</h3>
            <p>{{ body }}</p>
            <div class="s-reveal"><span>{{ reveal }}</span></div>
          </article>
        </div>
      </div>
    </section>

    <section class="block" id="polymarket" style="padding-top:0">
      <div class="wrap">
        <div class="block-head">
          <p class="eyebrow">Producto Core 01</p>
          <h2 class="h-sec">Agente Polymarket</h2>
          <p class="sub-sec">Analiza mercados BTC Up/Down: order book, probabilidad, edge y riesgo con decisiones auditables.</p>
        </div>
        <div class="carousel">
          <div class="car-slide">
            <div class="car-visual">
              <div class="scr">
                <div class="scr-head"><div class="t"><span class="d"></span>{{ activeSlide[1].toUpperCase() }}</div><span class="pill live">LIVE</span></div>
                <div class="scr-body">
                  <div class="two">
                    <div class="mini"><div class="ml">BTC Up · 5m</div><div class="mb mono-up">76%</div></div>
                    <div class="mini"><div class="ml">BTC Down · 5m</div><div class="mb mono-down">24%</div></div>
                  </div>
                  <div class="chart-box" style="margin-top:12px">
                    <div class="kv"><span class="k">BTC/USD · CHAINLINK</span><span class="v mono-up">{{ formattedBtc }} ▲</span></div>
                    <div class="ql-chart compact"><span v-for="n in 16" :key="n" :style="{ height: `${24 + ((n * 17) % 70)}%` }"></span></div>
                  </div>
                  <div class="codebox" style="margin-top:12px">{ "action": "NO_TRADE", "edge": -0.012, "audit": "on" }</div>
                </div>
              </div>
            </div>
            <div class="car-copy">
              <span class="c-step">{{ activeSlide[0] }}</span>
              <h3>{{ activeSlide[1] }}</h3>
              <p>{{ activeSlide[2] }}</p>
              <ul class="car-feats">
                <li v-for="item in activeSlide[3]" :key="item"><span class="ck">✓</span>{{ item }}</li>
              </ul>
            </div>
          </div>
          <div class="car-bar">
            <div class="car-dots">
              <button v-for="(_, i) in slides" :key="i" class="car-dot" :class="{ active: i === slide }" :aria-label="`Slide ${i + 1}`" @click="slide = i"></button>
              <span class="car-count"><b>{{ String(slide + 1).padStart(2, '0') }}</b> / {{ String(slides.length).padStart(2, '0') }}</span>
            </div>
            <div class="car-nav">
              <button class="car-arrow" @click="nextSlide(-1)">‹</button>
              <button class="car-arrow" @click="nextSlide(1)">›</button>
            </div>
          </div>
        </div>
      </div>
    </section>

    <section class="block" id="stocks" style="padding-top:0">
      <div class="wrap">
        <div class="block-head" style="max-width:780px">
          <p class="eyebrow">Producto Core 02</p>
          <h2 class="h-sec">Inteligencia de mercado accionario</h2>
          <p class="sub-sec">Watchlist, indicadores, senales del agente, momento y backtesting. Analisis y soporte a decisiones, sin promesas de rendimiento.</p>
        </div>
        <div class="site-bento">
          <article class="site-card site-card-large">
            <div class="b-head"><div><div class="b-sym">NVDA · NVIDIA</div><div class="b-price">{{ formattedNvda }}<span class="car"></span></div></div><span class="pill up">▲ 2.35%</span></div>
            <div class="ql-chart equity"><span v-for="n in 24" :key="n" :style="{ height: `${20 + ((n * 11) % 78)}%` }"></span></div>
            <div class="b-ind"><div class="bi"><span>MACD</span><b class="mono-up">+</b></div><div class="bi"><span>Tendencia</span><b class="mono-pri">Momentum</b></div><div class="bi"><span>VWAP</span><b>1,121.40</b></div></div>
          </article>
          <article class="site-card">
            <div class="b-head"><span class="b-lab">Watchlist</span><span class="pill live">LIVE</span></div>
            <div class="watch-mini" v-for="[sym, px, chg, sig] in watchlist" :key="sym"><b>{{ sym }}</b><span>{{ px }}</span><span :class="chg.startsWith('+') ? 'mono-up' : 'mono-down'">{{ chg }}</span><em>{{ sig }}</em></div>
          </article>
          <article class="site-card">
            <div class="b-head"><span class="b-lab">Senal del agente</span></div>
            <div class="sig-big mono-pri">MOMENTUM</div>
            <p class="sig-sub">3 de 4 reglas cumplidas. Esperar confirmacion de volumen.</p>
            <span class="sig-pill"><span class="sd"></span> WAIT</span>
          </article>
        </div>
      </div>
    </section>

    <section class="block" id="platform">
      <div class="wrap">
        <div class="block-head">
          <p class="eyebrow">Plataforma completa</p>
          <h2 class="h-sec">Mismo formato visual para todo quantlabs.site.</h2>
          <p class="sub-sec">El landing se transforma en sistema: producto, dashboard, consola, integraciones y paquetes usan la misma gramatica visual.</p>
        </div>
        <div class="product-grid">
          <article v-for="[title, body] in products" :key="title" class="product-card">
            <span class="product-kicker">QuantLabs</span>
            <h3>{{ title }}</h3>
            <p>{{ body }}</p>
          </article>
        </div>
        <div class="plat-grid">
          <article v-for="[title, body, tag] in platforms" :key="title" class="plat">
            <div class="p-ic">{{ tag }}</div>
            <div><b>{{ title }}</b><span>{{ body }}</span></div>
          </article>
        </div>
      </div>
    </section>

    <section class="block infra-band" id="infra">
      <div class="wrap">
        <div class="block-head center" style="max-width:720px">
          <p class="eyebrow" style="justify-content:center">Infraestructura local</p>
          <h2 class="h-sec">Tu IA vive dentro de tu empresa.</h2>
          <p class="sub-sec" style="margin-left:auto;margin-right:auto">Montamos un laboratorio local: hardware, modelos optimizados, almacenamiento privado y controles de operacion.</p>
        </div>
        <div class="infra-layout">
          <div class="infra-copy">
            <div class="infra-point"><b>Corre en tu hardware</b><span>NVIDIA Jetson Orin, servidor o estacion GPU en tu red.</span></div>
            <div class="infra-point"><b>Modelos locales</b><span>Llama, Qwen, Mistral o Phi sin cobro por token.</span></div>
            <div class="infra-point"><b>Sin datos a terceros</b><span>Tu informacion nunca sale de tu infraestructura.</span></div>
          </div>
          <div class="infra-image"><img :src="labImage" alt="Laboratorio privado de IA QuantLabs" /></div>
        </div>
      </div>
    </section>

    <section class="block pkg-band" id="packages">
      <div class="wrap">
        <div class="block-head center">
          <p class="eyebrow" style="justify-content:center">Paquetes de implementacion</p>
          <h2 class="h-sec">Elige el punto de partida.</h2>
          <p class="sub-sec" style="margin:16px auto 0">Cada paquete se entrega como sistema de IA local: modelo, interfaz, memoria, reglas y soporte.</p>
        </div>
        <div class="pkg-grid">
          <article v-for="[name, desc, feats, featured] in packages" :key="name" class="pkg" :class="{ featured }">
            <span class="pk-tag">{{ name }}</span>
            <h3>{{ name }}</h3>
            <p class="pk-desc">{{ desc }}</p>
            <div class="pk-price"><span class="amt">A medida</span></div>
            <ul class="pk-feats"><li v-for="feat in feats" :key="feat"><span class="ck">✓</span>{{ feat }}</li></ul>
            <div class="pk-cta"><a class="btn btn-md" :class="featured ? 'btn-primary' : 'btn-ghost'" href="mailto:info@quantlabs.site?subject=Cotizacion%20QuantLabs">Cotizar</a></div>
          </article>
        </div>
        <p class="pkg-note">Precios a medida segun alcance, datos, instalacion y soporte. IVA no incluido.</p>
      </div>
    </section>

    <section class="block" style="padding-top:0;padding-bottom:0">
      <div class="final">
        <div class="final-glow"></div>
        <div class="final-inner">
          <p class="eyebrow" style="justify-content:center">Empieza hoy</p>
          <h2>Construye tu IA privada <span class="accent">antes que tu competencia.</span></h2>
          <p>Implementamos agentes que viven dentro de tu infraestructura, respetan permisos y trabajan con tus datos.</p>
          <div class="final-cta"><a class="btn btn-primary btn-lg" href="mailto:info@quantlabs.site?subject=Demo%20QuantLabs%20AI%20Capital">Agendar demo</a><a class="btn btn-ghost btn-lg" href="/dashboard/">Ver dashboard</a></div>
        </div>
      </div>
    </section>
  </main>

  <footer class="footer">
    <div class="wrap">
      <div class="footer-inner">
        <div class="f-col">
          <div class="f-brand"><b>QuantLabs AI Capital</b></div>
          <p>Agentes IA locales para mercados, empresas e investigacion. Analisis, auditoria y soporte a decisiones.</p>
        </div>
        <div class="f-links">
          <div class="fl-group">
            <b>Producto</b>
            <a href="#polymarket" @click.prevent="go('polymarket')">Agente Polymarket</a>
            <a href="#stocks" @click.prevent="go('stocks')">Mercado accionario</a>
            <a href="#infra" @click.prevent="go('infra')">Infraestructura</a>
          </div>
          <div class="fl-group">
            <b>Empresa</b>
            <a href="#packages" @click.prevent="go('packages')">Paquetes</a>
            <a href="/login">Entrar</a>
            <a href="/dashboard/">Dashboard</a>
            <a href="mailto:info@quantlabs.site">Contacto</a>
          </div>
        </div>
      </div>
      <div class="f-legal"><span>© 2026 QuantLabs AI Capital</span><span>Sin garantia de rendimientos</span></div>
    </div>
  </footer>
</template>
