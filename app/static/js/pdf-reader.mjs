const reader = document.getElementById("reader-page");
const status = document.getElementById("reader-status");
const previous = document.getElementById("previous-page");
const next = document.getElementById("next-page");
const pageInput = document.getElementById("page-number");
const pageTotal = document.getElementById("page-total");
const zoom = document.getElementById("pdf-zoom");
const assets = new URL("../vendor/pdfjs-6.5.438/", import.meta.url);

let pdf;
let currentPage = 1;
let activeRender;
let revision = 0;

function message(text) {
  status.textContent = text;
  status.hidden = !text;
}

function fitScreenScale(page) {
  // The outer box stays the same size when scrollbars appear at higher zoom levels.
  const box = reader.getBoundingClientRect();
  const style = getComputedStyle(reader);
  const width = Math.floor(box.width - parseFloat(style.paddingLeft) - parseFloat(style.paddingRight));
  const height = Math.floor(box.height - parseFloat(style.paddingTop) - parseFloat(style.paddingBottom));
  return Math.min(Math.max(1, width) / page.width, Math.max(1, height) / page.height);
}

async function renderPage(resetScroll = false) {
  const id = ++revision;
  activeRender?.cancel();
  try {
    const page = await pdf.getPage(currentPage);
    if (id !== revision) return;

    const actual = page.getViewport({ scale: 1 });
    const scale = fitScreenScale(actual) * Number(zoom.value);
    const viewport = page.getViewport({ scale });
    const outputScale = Math.min(
      window.devicePixelRatio || 1,
      2,
      4096 / Math.max(viewport.width, viewport.height)
    );

    const canvas = document.createElement("canvas");
    canvas.width = Math.max(1, Math.floor(viewport.width * outputScale));
    canvas.height = Math.max(1, Math.floor(viewport.height * outputScale));
    canvas.style.width = viewport.width + "px";
    canvas.style.height = viewport.height + "px";
    canvas.setAttribute("role", "img");
    canvas.setAttribute("aria-label", `Page ${currentPage} of ${pdf.numPages}`);

    const render = page.render({
      canvas,
      viewport,
      transform: [outputScale, 0, 0, outputScale, 0, 0],
    });
    activeRender = render;
    await render.promise;
    if (id !== revision) return;

    reader.replaceChildren(canvas);
    if (resetScroll) reader.scrollTo(0, 0);
    message("");
  } catch (error) {
    if (id !== revision) return;
    message("This page could not be opened. Try another page.");
    console.error(error);
  } finally {
    if (id === revision) activeRender = undefined;
  }
}

function goToPage(page) {
  if (!Number.isInteger(page) || page < 1 || page > pdf.numPages) {
    pageInput.value = currentPage;
    return;
  }
  currentPage = page;
  pageInput.value = page;
  previous.disabled = page === 1;
  next.disabled = page === pdf.numPages;
  message("Opening page…");
  renderPage(true);
}

async function openPdf() {
  try {
    const { getDocument, GlobalWorkerOptions } = await import(new URL("pdf.min.mjs", assets));
    GlobalWorkerOptions.workerSrc = new URL("pdf.worker.min.mjs", assets).href;

    const task = getDocument({
      url: document.body.dataset.bookUrl,
      cMapUrl: new URL("cmaps/", assets).href,
      cMapPacked: true,
      iccUrl: new URL("iccs/", assets).href,
      standardFontDataUrl: new URL("standard_fonts/", assets).href,
      wasmUrl: new URL("wasm/", assets).href,
      disableStream: true,
      disableAutoFetch: true,
      rangeChunkSize: 256 * 1024,
    });
    pdf = await task.promise;

    pageInput.max = pdf.numPages;
    pageInput.disabled = false;
    pageTotal.textContent = `of ${pdf.numPages}`;
    zoom.disabled = false;
    previous.addEventListener("click", () => goToPage(currentPage - 1));
    next.addEventListener("click", () => goToPage(currentPage + 1));
    pageInput.addEventListener("change", () => goToPage(pageInput.valueAsNumber));
    zoom.addEventListener("change", () => renderPage(true));
    document.addEventListener("keydown", (event) => {
      if (event.defaultPrevented || event.altKey || event.ctrlKey || event.metaKey ||
          event.target?.closest?.("input, select, textarea, button, a")) return;
      if (event.key === "ArrowLeft" && !previous.disabled) {
        event.preventDefault();
        goToPage(currentPage - 1);
      } else if (event.key === "ArrowRight" && !next.disabled) {
        event.preventDefault();
        goToPage(currentPage + 1);
      }
    });

    if ("ResizeObserver" in window) {
      let { width, height } = reader.getBoundingClientRect();
      new ResizeObserver(() => {
        const size = reader.getBoundingClientRect();
        if (size.width === width && size.height === height) return;
        ({ width, height } = size);
        renderPage();
      }).observe(reader, { box: "border-box" });
    }
    goToPage(1);
  } catch (error) {
    if (error.status === 401) {
      message("Your session has expired. Return to the library to sign in again.");
    } else if (error.name === "PasswordException") {
      message("This PDF requires a password.");
    } else {
      message("This PDF could not be opened. Try refreshing the page.");
    }
    console.error(error);
  }
}

openPdf();
