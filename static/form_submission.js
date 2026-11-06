async function submitRequest(endpoint, payload, formFields = []) {
    if (formFields.some((formField) => !formField.reportValidity())) {
        return;
    }

    try {
        const fetchResponse = await fetch(endpoint, {
            method: "POST",
            body: JSON.stringify(payload),
            headers: {
                Accept: "application/json",
                "Content-Type": "application/json",
            },
        });

        let responseData;
        try {
            responseData = await fetchResponse.json();
        } catch {
            alert("提交失败：服务器返回的不是有效 JSON。");
            return;
        }

        if (
            !responseData ||
            typeof responseData.success !== "boolean" ||
            typeof responseData.message !== "string"
        ) {
            alert("提交失败：服务器返回的 JSON 格式不正确。");
            return;
        }

        if (!fetchResponse.ok || !responseData.success) {
            alert(responseData.message);
            return;
        }

        if (
            typeof responseData.redirect_url !== "string" ||
            responseData.redirect_url.length === 0
        ) {
            alert("提交失败：服务器未返回有效的跳转链接。");
            return;
        }

        alert(responseData.message);
        window.location.assign(responseData.redirect_url);
    } catch (requestError) {
        alert(
            `提交失败：${
                requestError instanceof Error
                    ? requestError.message
                    : "网络请求异常。"
            }`,
        );
    }
}
