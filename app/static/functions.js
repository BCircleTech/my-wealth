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

  try {
    const response = await fetch(uri, options);

    if (!response.ok) {
      throw new Error(`HTTP error: ${response.status}`);
    }

    const result = await response.json();

    if (!result.success) {
      throw new Error(result.message || "API request failed.");
    }

    return result.data;
  } catch (error) {
    alert(`请求失败: ${error.message}`);
    throw error;
  }
}

/**
 * 监听具有 value 属性的元素事件，并执行指定回调函数。
 */
function syncElementValue(elementId, eventName, callback) {
  const element = document.getElementById(elementId);

  if (!element || typeof element.addEventListener !== "function") {
    throw new Error(`Event target "${elementId}" not found.`);
  }

  const update = () => {
    if ("value" in element) {
      callback(element.value);
    } else {
      callback();
    }
  };

  element.addEventListener(eventName, (event) => {
    if (eventName === "reset") {
      setTimeout(update, 0);
    } else {
      update();
    }
  });
  update();
}

/**
 * 按下指定元素上的回车键时，触发另一个元素的 click 事件。
 */
function bindEnterKeyToClick(sourceElementId, targetElementId) {
  const sourceElement = document.getElementById(sourceElementId);
  if (!sourceElement || typeof sourceElement.addEventListener !== "function") {
    throw new Error(`Event target "${sourceElementId}" not found.`);
  }

  const targetElement = document.getElementById(targetElementId);
  if (!targetElement || typeof targetElement.click !== "function") {
    throw new Error(`Clickable target "${targetElementId}" not found.`);
  }

  sourceElement.addEventListener("keydown", (event) => {
    if (event.key === "Enter" && !event.altKey && !event.ctrlKey && !event.shiftKey) {
      event.preventDefault();
      targetElement.click();
    }
  });
}

/**
 * 请求 JSON 数据，并在指定时验证、重置表单。
 */
async function fetchJSONWithForm(uri, method = "GET", data = null, formId = null) {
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

  const result = await fetchJSON(uri, method, data);

  if (formId !== null) {
    form.reset();
  }

  return result;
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

/**
 * 根据数据对象和列 key 列表，生成并填充 thead。
 */
function populateTableHead(theadId, data, keys, textMaps = {}, classMaps = {}, groupedHeaderText = null) {
  const thead = document.getElementById(theadId);

  if (!(thead instanceof HTMLTableSectionElement)) {
    throw new Error(`Thead element "${theadId}" not found.`);
  }

  const tr = document.createElement("tr");

  keys.forEach((key) => {
    const th = document.createElement("th");
    const value = textMaps[key]?.(data, key) ?? data[key] ?? "";

    if (value instanceof Node) {
      th.appendChild(value);
    } else {
      th.textContent = value;
    }

    if (classMaps[key]) {
      th.className = classMaps[key];
    }

    tr.appendChild(th);
  });

  if (groupedHeaderText !== null) {
    const groupedTr = document.createElement("tr");
    const groupedTh = document.createElement("th");
    groupedTh.colSpan = keys.length;

    const value = groupedHeaderText?.() ?? "";

    if (value instanceof Node) {
      groupedTh.appendChild(value);
    } else {
      groupedTh.textContent = value;
    }

    groupedTr.appendChild(groupedTh);

    thead.replaceChildren(groupedTr, tr);
  } else {
    thead.replaceChildren(tr);
  }
}

function formatMoney(value, decimalPlaces = 2) {
  if (value !== null) {
    return new Intl.NumberFormat("en-US", {
      minimumFractionDigits: decimalPlaces,
      maximumFractionDigits: decimalPlaces,
    }).format(value);
  } else {
    return "";
  }
}

function formatExchangeRate(value) {
  if (value !== null) {
    return new Intl.NumberFormat("en-US", {
      useGrouping: false,
      minimumFractionDigits: 6,
      maximumFractionDigits: 6,
    }).format(Number(value));
  } else {
    return "";
  }
}

function formatDateTime(value, timeZone) {
  if (value !== null) {
    return new Intl.DateTimeFormat("zh-CN", {
      timeZone: timeZone,
      year: "numeric",
      month: "2-digit",
      day: "2-digit",
      hour: "2-digit",
      minute: "2-digit",
      second: "2-digit",
      hour12: false,
    }).format(new Date(value));
  } else {
    return "";
  }
}

function getQueryParam(name, uri = window.location.href) {
  const url = new URL(uri, window.location.origin);
  return url.searchParams.get(name);
}
