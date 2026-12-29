const DEFAULT_API_ENDPOINT = "https://f7d.huijiwiki.com/api.php";

class WikiClient {
  constructor(browser, options = {}) {
    if (!browser) {
      throw new Error("WikiClient 需要传入 BrowserManager 实例。");
    }

    this.browser = browser;
    this.apiEndpoint = options.apiEndpoint || DEFAULT_API_ENDPOINT;
    this.wikiBaseUrl = options.wikiBaseUrl || "https://f7d.huijiwiki.com/wiki/";
    this.apiGated = Boolean(options.preferWeb);
  }

  // 封装 MediaWiki API 请求。Collector 不允许直接拼 API，必须走这里。
  async request(params) {
    const url = this.#buildApiUrl(params);
    const result = await this.browser.download(url, null, {
      headers: {
        accept: "application/json,text/plain,*/*",
      },
      throwOnError: false,
    });

    const text = result.buffer.toString("utf8");
    if (result.status !== 200 || !text.trim().startsWith("{")) {
      throw new Error(
        [
          "MediaWiki API 未返回 JSON。",
          `HTTP：${result.status}`,
          `Content-Type：${result.headers["content-type"] || "unknown"}`,
          `Preview：${text.slice(0, 300)}`,
        ].join("\n")
      );
    }

    return JSON.parse(text);
  }

  // 获取单页完整信息：页面基础信息、分类、解析后的 HTML、链接和页面引用图片名。
  // 当灰机 Wiki 对匿名 api.php 返回 huiji-gate-denied 时，自动切换为公开网页 DOM 读取模式。
  async get_page(title) {
    if (this.apiGated) {
      return this.#get_page_via_web(title);
    }

    const info = await this.request({
      action: "query",
      prop: "info|categories",
      titles: title,
      cllimit: "500",
      redirects: "1",
    });

    if (info.error?.code === "huiji-gate-denied") {
      this.apiGated = true;
      return this.#get_page_via_web(title);
    }

    const page = info.query?.pages?.[0];
    if (!page || page.missing) {
      throw new Error(`页面不存在：${title}`);
    }

    const parsed = await this.request({
      action: "parse",
      page: page.title,
      prop: "text|images|categories|links|displaytitle|sections",
      redirects: "1",
      disableeditsection: "1",
    });

    if (parsed.error?.code === "huiji-gate-denied") {
      this.apiGated = true;
      return this.#get_page_via_web(title);
    }

    const parse = parsed.parse;

    return {
      title: parse.title || page.title,
      displayTitle: parse.displaytitle || parse.title || page.title,
      pageid: page.pageid,
      touched: page.touched,
      sourceUrl: `${this.wikiBaseUrl}${encodeURIComponent(page.title).replace(/%20/g, "_")}`,
      categories: (page.categories || []).map((item) => item.title.replace(/^分类:/, "")),
      html: parse.text || "",
      imageNames: parse.images || [],
      links: parse.links || [],
      sections: parse.sections || [],
      raw: {
        info,
        parsed,
      },
    };
  }

  // 直接打开公开 Wiki 网页并从渲染后的 DOM 提取正文与元数据（免登录灰机账号）。
  async #get_page_via_web(title) {
    const normalizedPath = String(title || "").trim().replace(/ /g, "_");
    const targetUrl = `${this.wikiBaseUrl}${encodeURIComponent(normalizedPath).replace(/%2F/gi, "/")}`;

    await this.browser.goto(targetUrl);
    await this.browser.wait_ready({ settleMs: 1200 });

    const extracted = await this.browser.page.evaluate(() => {
      const mwConfig = window.mw && window.mw.config && typeof window.mw.config.get === "function"
        ? window.mw.config
        : null;

      const wgPageName = mwConfig ? mwConfig.get("wgPageName") : "";
      const wgTitle = mwConfig ? mwConfig.get("wgTitle") : "";
      const wgArticleId = mwConfig ? Number(mwConfig.get("wgArticleId") || 0) : null;
      const wgCategories = mwConfig ? mwConfig.get("wgCategories") || [] : [];
      const firstHeadingEl = document.querySelector("#firstHeading");
      const displayTitle = firstHeadingEl ? firstHeadingEl.textContent.trim() : "";

      const noArticle = Boolean(document.querySelector(".noarticletext")) || (mwConfig && wgArticleId === 0);
      const parserOutput =
        document.querySelector("#mw-content-text .mw-parser-output") ||
        document.querySelector("#mw-content-text");

      if (noArticle) {
        return {
          missing: true,
          blocked: false,
          title: wgPageName ? wgPageName.replace(/_/g, " ") : displayTitle,
          url: window.location.href,
        };
      }

      if (!parserOutput) {
        return {
          missing: false,
          blocked: true,
          title: document.title || "",
          preview: (document.body?.innerText || "").slice(0, 200),
          url: window.location.href,
        };
      }

      // 克隆 DOM 并移除编辑按钮，避免正文混入“[编辑]”标签。
      const clone = parserOutput.cloneNode(true);
      clone.querySelectorAll(".mw-editsection").forEach((el) => el.remove());

      const linkSet = new Set();
      clone.querySelectorAll('a[href^="/wiki/"]').forEach((a) => {
        const href = a.getAttribute("href") || "";
        const rawSlug = href.slice("/wiki/".length).split("#")[0].split("?")[0];
        if (!rawSlug) return;
        try {
          const decoded = decodeURIComponent(rawSlug).replace(/_/g, " ");
          if (!/^(特殊|Special|分类|Category|文件|File|模板|Template|帮助|Help|用户|User|讨论|Talk):/i.test(decoded)) {
            linkSet.add(decoded);
          }
        } catch {
          // 忽略非法编码链接
        }
      });

      const imageSet = new Set();
      clone.querySelectorAll("img").forEach((img) => {
        const alt = (img.getAttribute("alt") || "").trim();
        if (alt && /\.(png|jpe?g|gif|webp|svg)$/i.test(alt)) {
          imageSet.add(alt);
        }
      });
      clone.querySelectorAll('a[href*="/wiki/File:"], a[href*="/wiki/%E6%96%87%E4%BB%B6:"]').forEach((a) => {
        const href = a.getAttribute("href") || "";
        const rawSlug = href.slice("/wiki/".length).split("#")[0].split("?")[0];
        try {
          const decoded = decodeURIComponent(rawSlug).replace(/^(File|文件):/i, "").replace(/_/g, " ");
          if (decoded) imageSet.add(decoded);
        } catch {
          // 忽略
        }
      });

      const sections = [];
      clone.querySelectorAll("h2, h3, h4").forEach((heading, idx) => {
        const line = heading.textContent.trim();
        if (!line) return;
        sections.push({
          index: String(idx + 1),
          level: heading.tagName.slice(1),
          line,
        });
      });

      return {
        missing: false,
        title: (wgPageName || wgTitle || displayTitle).replace(/_/g, " "),
        displayTitle: displayTitle || (wgPageName || wgTitle).replace(/_/g, " "),
        pageid: wgArticleId || null,
        touched: "",
        sourceUrl: window.location.href,
        categories: Array.isArray(wgCategories) ? wgCategories : [],
        html: clone.innerHTML,
        imageNames: Array.from(imageSet),
        links: Array.from(linkSet).map((t) => ({ ns: 0, title: t })),
        sections,
      };
    });

    if (!extracted || extracted.blocked) {
      throw new Error(
        `页面加载受限（可能触发站点频率限制或临时验证）：${title} | 标题=${extracted?.title || ""} | 预览=${extracted?.preview || ""}`
      );
    }

    if (extracted.missing) {
      throw new Error(`页面不存在：${title}`);
    }

    return {
      title: extracted.title || title,
      displayTitle: extracted.displayTitle || extracted.title || title,
      pageid: extracted.pageid,
      touched: extracted.touched || "",
      sourceUrl: extracted.sourceUrl || targetUrl,
      categories: extracted.categories || [],
      html: extracted.html || "",
      imageNames: extracted.imageNames || [],
      links: extracted.links || [],
      sections: extracted.sections || [],
      raw: {
        mode: "web_dom",
        url: extracted.sourceUrl || targetUrl,
      },
    };
  }

  // 获取页面原始 Wiki 文本。该接口仅用于检查模板、子页面与条件分支，
  // 不负责解析正文，也不会自动递归采集被引用页面。
  async get_wikitext(title) {
    const response = await this.request({
      action: "parse",
      page: title,
      prop: "wikitext",
      redirects: "1",
    });

    if (!response.parse) {
      throw new Error(`无法取得页面 Wiki 文本：${title}`);
    }

    return {
      title: response.parse.title || title,
      pageid: response.parse.pageid || null,
      wikitext: response.parse.wikitext || "",
    };
  }

  // 搜索页面。第一版只作为调试/人工定位入口，不用于全站同步。
  async search(keyword, limit = 10) {
    const response = await this.request({
      action: "query",
      list: "search",
      srsearch: keyword,
      srlimit: String(limit),
    });

    return response.query?.search || [];
  }

  // 获取某个分类的成员。第一版只提供能力，不在 Collector 中做批量分类同步。
  async get_category_members(category, limit = 50) {
    const title = category.startsWith("分类:") ? category : `分类:${category}`;
    const response = await this.request({
      action: "query",
      list: "categorymembers",
      cmtitle: title,
      cmlimit: String(limit),
    });

    return response.query?.categorymembers || [];
  }

  // 获取图片信息。只解析 URL 和元数据，不下载图片文件。
  async get_image_info(filenames) {
    const names = Array.isArray(filenames) ? filenames : [filenames];
    const cleanNames = [...new Set(names.filter(Boolean))];
    const chunks = [];

    for (let index = 0; index < cleanNames.length; index += 50) {
      chunks.push(cleanNames.slice(index, index + 50));
    }

    const images = [];
    if (this.apiGated) {
      for (const name of cleanNames) {
        const clean = name.replace(/^(File|文件):/, "");
        images.push({
          title: `File:${clean}`,
          name: clean,
          file_page: `${this.wikiBaseUrl}${encodeURIComponent(`File:${clean}`).replace(/%20/g, "_")}`,
          url: "",
          mime: "",
          size: null,
          width: null,
          height: null,
          missing: false,
        });
      }
      return images;
    }

    for (const chunk of chunks) {
      const titles = chunk
        .map((name) => (name.startsWith("File:") || name.startsWith("文件:") ? name : `File:${name}`))
        .join("|");

      const response = await this.request({
        action: "query",
        prop: "imageinfo",
        titles,
        iiprop: "url|mime|size|dimensions",
      });

      if (response.error?.code === "huiji-gate-denied") {
        this.apiGated = true;
        return this.get_image_info(cleanNames);
      }

      for (const page of response.query?.pages || []) {
        const info = page.imageinfo?.[0];
        images.push({
          title: page.title,
          name: page.title.replace(/^(File|文件):/, ""),
          file_page: `https://f7d.huijiwiki.com/wiki/${encodeURIComponent(page.title).replace(/%20/g, "_")}`,
          url: info?.url || "",
          mime: info?.mime || "",
          size: info?.size || null,
          width: info?.width || null,
          height: info?.height || null,
          missing: Boolean(page.missing),
        });
      }
    }

    return images;
  }

  // 页面列表接口。第一版仅提供 API 封装，不做全站同步。
  async list_all_pages(limit = 50, from = null) {
    const params = {
      action: "query",
      list: "allpages",
      aplimit: String(limit),
    };

    if (from) {
      params.apfrom = from;
    }

    const response = await this.request(params);
    return {
      pages: response.query?.allpages || [],
      continue: response.continue || null,
    };
  }

  #buildApiUrl(params) {
    const query = new URLSearchParams({
      format: "json",
      formatversion: "2",
      ...params,
    });

    return `${this.apiEndpoint}?${query.toString()}`;
  }
}

module.exports = {
  WikiClient,
};
