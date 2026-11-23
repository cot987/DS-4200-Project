// Draws the interactive charts.
//
// Each chart is a Vega-Lite spec (JSON) that Altair saved into charts/.
// Every <div class="vis" data-spec="charts/....json"> on the page gets the chart
// named in its data-spec attribute. charts/config.json holds the font and title
// style shared by all charts (the two PNGs were exported with the same file).

async function loadJson(url) {
  // "no-cache" asks the server whether the file changed, so a rerun chart shows up on reload
  const response = await fetch(url, { cache: "no-cache" });
  if (!response.ok) throw new Error(`${url}: ${response.status}`);
  return response.json();
}

async function drawChart(element, config) {
  try {
    const spec = await loadJson(element.dataset.spec);
    element.textContent = ""; // remove the "Loading chart…" text
    await vegaEmbed(element, spec, {
      actions: false, // hide the "…" export menu
      renderer: "svg",
      config,
    });
  } catch (error) {
    console.error(error);
    element.textContent =
      "This chart couldn't load. If you opened this file directly, run " +
      "`python3 -m http.server` in the project folder and visit http://localhost:8000.";
  }
}

async function main() {
  const config = await loadJson("charts/config.json").catch(() => ({}));
  // Wait for Inter so chart text is measured in the right font
  await document.fonts.load("16px Inter").catch(() => {});
  document.querySelectorAll(".vis[data-spec]").forEach((el) => drawChart(el, config));
}

main();
