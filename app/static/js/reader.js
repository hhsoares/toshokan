const readerStatus = document.getElementById("reader-status");
const previous = document.getElementById("previous-page");
const next = document.getElementById("next-page");
const contents = document.getElementById("contents");

function showError(message) {
  readerStatus.textContent = message;
  readerStatus.hidden = false;
}

function addContents(chapters, depth = 0) {
  for (const chapter of chapters) {
    if (chapter.href && chapter.label?.trim()) {
      const label = "  ".repeat(depth) + chapter.label.trim();
      contents.add(new Option(label, chapter.href));
    }
    addContents(chapter.subitems || [], depth + 1);
  }
}

async function openReader() {
  if (typeof window.ePub !== "function" || !window.JSZip) {
    showError("The EPUB reader could not load. Refresh the page to try again.");
    return;
  }

  try {
    const response = await fetch(document.body.dataset.bookUrl);
    if (response.status === 401) {
      showError("Your session has expired. Open the library and sign in again.");
      return;
    }
    if (!response.ok) throw new Error("EPUB request failed");

    const book = window.ePub({ replacements: "blobUrl" });
    await book.open(await response.arrayBuffer(), "binary");
    const rendition = book.renderTo("reader-page", {
      width: "100%",
      height: "100%",
      spread: "none",
      allowScriptedContent: false,
    });

    let moving = false;
    let edges = { atStart: true, atEnd: false };
    const updateControls = () => {
      previous.disabled = moving || edges.atStart;
      next.disabled = moving || edges.atEnd;
      contents.disabled = moving;
    };

    async function move(action) {
      if (moving) return;
      moving = true;
      updateControls();
      readerStatus.hidden = true;
      try {
        await action();
      } catch (error) {
        showError("This page could not be opened. Try another page or chapter.");
        console.error(error);
      } finally {
        moving = false;
        updateControls();
      }
    }

    function useArrowKeys(event) {
      if (event.defaultPrevented || event.altKey || event.ctrlKey || event.metaKey ||
          event.target?.closest?.("input, select, textarea, button, a, [contenteditable]")) return;
      if (event.key === "ArrowLeft" && !previous.disabled) {
        event.preventDefault();
        previous.click();
      }
      if (event.key === "ArrowRight" && !next.disabled) {
        event.preventDefault();
        next.click();
      }
    }

    rendition.on("relocated", (location) => {
      edges = location;
      updateControls();
    });

    await rendition.display();
    readerStatus.hidden = true;
    updateControls();
    previous.addEventListener("click", () => move(() => rendition.prev()));
    next.addEventListener("click", () => move(() => rendition.next()));
    document.addEventListener("keydown", useArrowKeys);
    rendition.on("keydown", useArrowKeys);

    book.loaded.navigation.then((navigation) => {
      addContents(navigation.toc);
      contents.hidden = contents.options.length < 2;
    }).catch((error) => console.warn("Could not load the table of contents.", error));
    contents.addEventListener("change", () => {
      const href = contents.value;
      contents.value = "";
      if (href) move(() => rendition.display(href));
    });
  } catch (error) {
    showError("This EPUB could not be opened. The file may be damaged or protected.");
    console.error(error);
  }
}

openReader();
