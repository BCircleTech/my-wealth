/**
 * 发送 HTTP 请求并返回 JSON 响应中的 data。
 */
async function fetchJSON(uri, method = "GET", data = null) {
  const options = {
    method: method.toUpperCase(),
    headers: {},
  };

  if (method.toUpperCase() !== "GET") {
    options.headers["Content-Type"] = "application/json";
    if (data !== null) {
      options.body = JSON.stringify(data);
    }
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

/**
 * 将 select 当前选中的 value 同步到指定元素的 textContent。
 */
function syncSelectValueToText(selectId, targetSelector) {
  const select = document.getElementById(selectId);

  if (!(select instanceof HTMLSelectElement)) {
    throw new Error(`Select element "${selectId}" not found.`);
  }

  const updateText = () => {
    document.querySelectorAll(targetSelector).forEach((element) => {
      element.textContent = select.value;
    });
  };

  select.addEventListener("change", updateText);
  updateText();
}

/**
 * 根据给定的选项列表和文字映射，填充 select。
 */
function populateSelectOptions(selectId, options, labels = {}) {
  const select = document.getElementById(selectId);

  if (!(select instanceof HTMLSelectElement)) {
    throw new Error(`Select element "${selectId}" not found.`);
  }

  select.replaceChildren(
    ...options.map((value) => {
      const option = document.createElement("option");
      option.value = value;
      option.textContent = labels[value] ?? value;
      return option;
    }),
  );
}

/**
 * 验证并提交指定表单的数据。
 */
async function submitFormJSON(uri, data, formId = null) {
  let form = null;
  if (formId !== null) {
    form = document.getElementById(formId);

    if (!(form instanceof HTMLFormElement)) {
      throw new Error(`Form element "${formId}" not found.`);
    }

    if (!form.reportValidity()) {
      return null;
    }
  }

  const result = await fetchJSON(uri, "POST", data);

  if (formId !== null) {
    form.reset();
  }

  return result;
}

/**
 * 根据数据列表和列 key 列表，生成并填充 tbody。
 */
function populateTableBody(tbodyId, dataList, keys, textMaps = {}, classMaps = {}) {
  const tbody = document.getElementById(tbodyId);

  if (!(tbody instanceof HTMLTableSectionElement)) {
    throw new Error(`Tbody element "${tbodyId}" not found.`);
  }

  const rows = dataList.map((item) => {
    const tr = document.createElement("tr");

    keys.forEach((key) => {
      const td = document.createElement("td");
      const value = textMaps[key]?.(item, key) ?? item[key] ?? "";

      if (value instanceof Node) {
        td.appendChild(value);
      } else {
        td.textContent = value;
      }

      if (classMaps[key]) {
        td.className = classMaps[key];
      }

      tr.appendChild(td);
    });

    return tr;
  });

  tbody.replaceChildren(...rows);
}
