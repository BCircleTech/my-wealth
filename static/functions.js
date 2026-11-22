function syncSelectText(selectId, targetSelector) {
  const select = document.getElementById(selectId);

  if (!select || select.tagName !== "SELECT") {
    throw new Error(`Select element "${selectId}" not found.`);
  }

  const update = () => {
    document.querySelectorAll(targetSelector).forEach((element) => {
      element.textContent = select.value;
    });
  };

  select.addEventListener("change", update);
  update();
}

async function requestJSON(uri, method = "GET", json = null) {
  const options = {
    method,
    headers: {
      "Content-Type": "application/json",
    },
  };

  if (method !== "GET" && json !== null) {
    options.body = JSON.stringify(json);
  }

  const response = await fetch(uri, options);

  if (!response.ok) {
    throw new Error(`HTTP error: ${response.status}`);
  }

  const result = await response.json();

  if (!result.success) {
    throw new Error(result.message || "API request failed.");
  }

  return result.data;
}
