// The privacy page follows the theme picked on the main page. Runs before the body is drawn.
try {
  const theme = JSON.parse(localStorage.getItem("theme"));
  if (theme === "light") document.documentElement.dataset.theme = "light";
} catch (error) {
  // A broken stored value only means the default dark theme.
  console.warn("theme", error);
}
