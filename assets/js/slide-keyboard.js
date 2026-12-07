function slideKeyboardCondition(event) {
  const { key, altKey, ctrlKey, shiftKey, metaKey, target } = event;
  if (key !== "ArrowLeft" && key !== "ArrowRight") return true;

  // Reserve Alt+Left/Right for browser history and use Ctrl to skip fragments.
  if (altKey) return false;
  if (!ctrlKey || shiftKey || metaKey) return true;

  if (target?.isContentEditable || target?.closest?.("input, textarea, .speaker-notes")) {
    return false;
  }
  if (Reveal.isPaused() || Reveal.isOverlayOpen?.()) return false;

  const { navigationMode, rtl } = Reveal.getConfig();
  const linear = navigationMode === "linear" ||
    !Reveal.hasHorizontalSlides() || !Reveal.hasVerticalSlides();
  const left = key === "ArrowLeft";
  let direction = left ? "left" : "right";
  if (linear && !Reveal.isOverview()) {
    direction = left !== rtl ? "prev" : "next";
  }

  event.preventDefault();
  Reveal[direction]({ skipFragments: true });
  return false;
}
