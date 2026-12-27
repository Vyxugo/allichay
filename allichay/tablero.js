// hoja, tierra, quinua, maíz, flor de papa, palta, corteza, piedra
const TONOS = ["#3d6b1f", "#8a4b1f", "#a3305f", "#946000", "#6e4a8c", "#56690f", "#6b5138", "#4f5a49"];
const NS = "http://www.w3.org/1999/xhtml";
const corte = (t) => t.replaceAll("_", "_\u200b"); // deja partir los nombres largos en el guion bajo
const limitar = (x) => Math.max(0, Math.min(1, x));
const suave = (x) => (x < 0.5 ? 4 * x ** 3 : 1 - (-2 * x + 2) ** 3 / 2);

function crear(clase, padre, texto) {
  const e = document.createElementNS(NS, "div");
  e.className = clase;
  if (texto !== undefined) e.textContent = texto;
  padre.appendChild(e);
  return e;
}

export default function montar({ data, parentElement }) {
  const raiz = parentElement.querySelector(".tablero");
  // Streamlit vuelve a llamar en cada cambio de la página: si los datos son los mismos, no se reinicia.
  const firma = JSON.stringify(data);
  if (raiz.firma === firma) return raiz.fin;
  raiz.fin?.();
  raiz.firma = firma;
  const lienzo = raiz.querySelector(".lienzo");
  const barra = raiz.querySelector("input");
  const boton = raiz.querySelector("button");
  const frase = raiz.querySelector(".frase");
  const puntas = [...raiz.querySelectorAll(".punta")];
  lienzo.replaceChildren();
  // En pantallas angostas se ven menos columnas, para que los nombres se lean completos.
  const angosto = lienzo.clientWidth < 560, topeA = angosto ? 6 : 99, topeB = angosto ? 5 : 99;
  const antes = { ...data.antes, columnas: Math.min(data.antes.columnas, topeA), letras: data.antes.letras.slice(0, topeA) };
  const despues = { ...data.despues, columnas: data.despues.columnas.slice(0, topeB) };
  const cabe = (x) => x && x[1] < topeA;
  const vuelos = data.vuelos.filter((v) => v.a[1] < topeB && (cabe(v.de) || !(v.doble || v.sigue))).map((v) => (cabe(v.de) ? v : { ...v, de: null }));
  const sobran = [...data.sobran, ...data.vuelos.filter((v) => v.de && v.a[1] >= topeB)].filter((s) => cabe(s.de));
  const T = data.textos;
  barra.setAttribute("aria-label", T.barra);
  puntas.forEach((e, i) => { e.textContent = i ? T.fin : T.inicio; });
  const quieto = matchMedia("(prefers-reduced-motion: reduce)").matches;
  let p = 0, cuadro = 0, ocupado = false, espera = false;

  const rejaA = [], rejaB = [];
  for (let f = 0; f < antes.filas; f++) for (let c = 0; c < antes.columnas; c++) rejaA.push([crear("hueco", lienzo), f, c]);
  for (let f = 0; f < despues.filas; f++) for (let c = 0; c < despues.columnas.length; c++) rejaB.push([crear("hueco final", lienzo), f, c]);
  const letras = antes.letras.map((l) => crear("regla", lienzo, l));
  const numeros = Array.from({ length: antes.filas }, (_, f) => crear("regla", lienzo, antes.primera + f));
  const caen = sobran.map((s, i) => ({ ...s, i, e: crear("ficha sobra" + (s.quitada ? " quitada" : ""), lienzo, s.antes) }));
  const orden = [...vuelos].sort((a, b) => a.a[0] - b.a[0] || a.a[1] - b.a[1]);
  const vuelan = orden.map((v, i) => {
    const e = crear("ficha" + (v.a[0] < 0 ? " cabeza" : "") + (v.duda ? " duda" : "") + (v.doble || v.sigue ? " doble" : ""), lienzo);
    e.style.setProperty("--tono", TONOS[v.a[1] % TONOS.length]);
    const t1 = crear("t", e, v.antes), t2 = crear("t", e, v.a[0] < 0 ? corte(v.despues) : v.duda ? T.falta : v.despues);
    return { ...v, i, e, t1, t2 };
  });

  let M;
  function medir() {
    const W = lienzo.clientWidth;
    if (!W) return;
    if (espera) { espera = false; andar(1100); }
    if (W < 560 !== angosto) { raiz.firma = null; montar({ data, parentElement }); return; }
    const chico = W < 560, alto = chico ? 27 : 34, letra = chico ? 12 : 15, sep = 1;
    const largoA = Array(antes.columnas).fill(4), largoB = despues.columnas.map((n) => Math.max(...n.split("_").map((x) => x.length), 4) + 1);
    for (const v of [...sobran, ...vuelos]) if (v.de) largoA[v.de[1]] = Math.max(largoA[v.de[1]], Math.min(v.antes.length, 13));
    for (const v of vuelos) if (v.a[0] >= 0) largoB[v.a[1]] = Math.max(largoB[v.a[1]], Math.min(v.despues.length, 13));
    const repartir = (l, margen) => {
      const W = lienzo.clientWidth - margen;
      const ideal = l.map((n) => n * letra * 0.62 + (chico ? 12 : 34)), suma = ideal.reduce((a, b) => a + b, 0) + sep * (l.length - 1);
      const k = suma > W ? (W - sep * (l.length - 1)) / (suma - sep * (l.length - 1)) : Math.min(angosto ? 1.35 : 2.1, W / suma);
      let x = 0; const cols = ideal.map((w) => { const r = [x, w * k]; x += w * k + sep; return r; });
      const libre = Math.max(0, (W - x + sep) / 2);
      return cols.map(([a, w]) => [a + libre + margen, w]);
    };
    const regla = chico ? 18 : 24, lado = chico ? 20 : 34;
    lienzo.style.fontSize = letra + "px";
    const B = repartir(largoB, 0), titulos = vuelan.filter((v) => v.a[0] < 0);
    for (const v of titulos) v.e.style.width = B[v.a[1]][1] + "px";
    const cab = Math.max(alto + 6, ...titulos.map((v) => v.t2.scrollHeight + 12)); // el título más largo decide el alto
    M = { alto, sep, cab, regla, A: repartir(largoA, lado), B };
    M.hA = regla + antes.filas * (alto + sep); M.hB = cab + sep + despues.filas * (alto + sep);
    letras.forEach((e, c) => poner(e, M.A[c][0], 0, M.A[c][1], regla - sep));
    numeros.forEach((e, f) => poner(e, M.A[0][0] - lado, regla + f * (alto + sep), lado - sep, alto));
    for (const [e, f, c] of rejaA) poner(e, M.A[c][0], regla + f * (alto + sep), M.A[c][1], alto);
    for (const [e, f, c] of rejaB) poner(e, M.B[c][0], cab + sep + f * (alto + sep), M.B[c][1], alto);
    pintar();
  }
  const poner = (e, x, y, w, h, giro = 0) => { e.style.width = w + "px"; e.style.height = h + "px"; e.style.transform = `translate(${x}px,${y}px) rotate(${giro}deg)`; };

  function pintar() {
    if (!M) return;
    const { alto, sep, cab, regla, A, B } = M, paso = alto + sep;
    lienzo.style.height = M.hA + (Math.max(M.hB, 120) - M.hA) * suave(limitar((p - 0.62) / 0.38)) + "px";
    lienzo.style.setProperty("--ida", 1 - limitar(p / 0.35));
    lienzo.style.setProperty("--fin", limitar((p - 0.7) / 0.3));
    for (const s of caen) {
      const u = limitar((p - (s.i % 9) * 0.012) / 0.24);
      poner(s.e, A[s.de[1]][0], regla + s.de[0] * paso + u * u * 130, A[s.de[1]][1], alto, u * ((s.i * 47) % 50 - 25));
      s.e.style.opacity = 1 - u;
    }
    for (const v of vuelan) {
      const inicio = 0.16 + 0.5 * (v.i / Math.max(1, vuelan.length)), u = suave(limitar((p - inicio) / 0.3));
      const xb = B[v.a[1]][0], wb = B[v.a[1]][1], yb = v.a[0] < 0 ? 0 : cab + sep + v.a[0] * paso, hb = v.a[0] < 0 ? cab : alto;
      if (v.de) {
        const xa = A[v.de[1]][0], wa = A[v.de[1]][1], ya = regla + v.de[0] * paso, arco = Math.sin(Math.PI * u);
        poner(v.e, xa + (xb - xa) * u, ya + (yb - ya) * u - arco * 22, wa + (wb - wa) * u, alto + (hb - alto) * u, arco * ((v.i * 31) % 14 - 7));
        v.e.style.zIndex = u > 0 && u < 1 ? 3 : 2;
      } else { poner(v.e, xb, yb, wb, hb); v.e.style.opacity = u; }
      if (v.doble || v.sigue) v.e.style.opacity = 1 - limitar((u - 0.8) / 0.2);
      v.t1.style.opacity = v.antes === v.despues ? 0 : 1 - limitar(u * 2.2);
      v.t2.style.opacity = v.antes === v.despues ? 1 : limitar(u * 2.2 - 1.2);
      v.e.style.setProperty("--u", u);
      v.e.classList.toggle("llego", u > 0.98);
    }
    barra.value = Math.round(p * 1000);
    barra.style.setProperty("--p", p * 100 + "%");
    const n = despues.total, c = data.despues.ancho, ve = despues.columnas.length;
    frase.textContent = p < 0.03 ? T.llega : p < 0.24 ? (sobran.some((s) => s.quitada) ? T.quita : T.busca)
      : p < 0.95 ? T.lleva : T.lista.replace("{n}", n).replace("{c}", c) + (ve < c ? T.ves.replace("{v}", ve) : "");
    puntas.forEach((e, i) => e.setAttribute("aria-pressed", i ? p > 0.97 : p < 0.03));
    boton.textContent = ocupado ? T.pausa : p > 0.95 ? T.repetir : T.ordenar;
  }

  function parar() { ocupado = false; cancelAnimationFrame(cuadro); pintar(); }
  function andar(espera = 0) {
    if (p > 0.95) p = 0;
    ocupado = true;
    let previo = 0, falta = espera;
    const seguir = (t) => {
      if (!ocupado) return;
      const dt = previo ? Math.min(120, t - previo) : 0; previo = t;
      if (falta > 0) falta -= dt; else p = limitar(p + dt / 3600);
      if (p >= 1) return parar();
      pintar(); cuadro = requestAnimationFrame(seguir);
    };
    pintar(); cuadro = requestAnimationFrame(seguir);
  }

  // Las puntas de la barra llevan a la hoja original o a la ordenada
  function llevar(meta) {
    parar();
    if (quieto) { p = meta; return pintar(); }
    ocupado = true;
    const desde = p, largo = 200 + 700 * Math.abs(meta - desde);
    let t0 = 0;
    const seguir = (t) => {
      if (!ocupado) return;
      t0 ||= t;
      const u = limitar((t - t0) / largo);
      p = desde + (meta - desde) * u;
      if (u >= 1) return parar();
      pintar(); cuadro = requestAnimationFrame(seguir);
    };
    cuadro = requestAnimationFrame(seguir);
  }

  puntas.forEach((e, i) => { e.onclick = () => llevar(i); });
  boton.onclick = () => (ocupado ? parar() : andar());
  barra.oninput = () => { ocupado = false; p = barra.value / 1000; pintar(); };
  let toque = null;
  lienzo.onpointerdown = (e) => { toque = [e.clientX, p]; };
  lienzo.onpointermove = (e) => {
    if (!toque || Math.abs(e.clientX - toque[0]) < 6 && !lienzo.hasPointerCapture(e.pointerId)) return;
    lienzo.setPointerCapture(e.pointerId);
    ocupado = false; p = limitar(toque[1] + (e.clientX - toque[0]) / (lienzo.clientWidth * 0.8)); pintar();
  };
  lienzo.onpointerup = lienzo.onpointercancel = () => { toque = null; };
  const vigia = new ResizeObserver(medir);
  vigia.observe(lienzo);
  p = data.inicio ?? (quieto ? 1 : 0);
  espera = !quieto && data.inicio === undefined; // en una pestaña cerrada, empieza al abrirla
  medir();
  return (raiz.fin = () => { ocupado = false; cancelAnimationFrame(cuadro); vigia.disconnect(); raiz.firma = null; });
}
