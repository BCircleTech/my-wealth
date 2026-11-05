const forms = document.querySelectorAll("form");

forms.forEach((form) => {
    form.addEventListener("submit", async (event) => {
        event.preventDefault();

        try {
            const response = await fetch(form.action, {
                method: form.method,
                body: new FormData(form),
                headers: { Accept: "application/json" },
            });

            let result;
            try {
                result = await response.json();
            } catch {
                alert("提交失败：服务器返回的不是有效 JSON。");
                return;
            }

            if (
                !result ||
                typeof result.success !== "boolean" ||
                typeof result.message !== "string"
            ) {
                alert("提交失败：服务器返回的 JSON 格式不正确。");
                return;
            }

            if (!response.ok || !result.success) {
                alert(result.message);
                return;
            }

            if (
                typeof result.redirect_url !== "string" ||
                result.redirect_url.length === 0
            ) {
                alert("提交失败：服务器未返回有效的跳转链接。");
                return;
            }

            alert(result.message);
            window.location.assign(result.redirect_url);
        } catch (error) {
            alert(
                `提交失败：${
                    error instanceof Error ? error.message : "网络请求异常。"
                }`,
            );
        }
    });
});
