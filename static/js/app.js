/* Campus Lost & Found — client behaviour */
(function () {
  "use strict";

  var ICONS = {
    search: '<circle cx="11" cy="11" r="7"/><path d="m16.5 16.5 4.5 4.5"/>',
    pin: '<path d="M12 21s7-6.1 7-11a7 7 0 1 0-14 0c0 4.9 7 11 7 11Z"/><circle cx="12" cy="10" r="2.5"/>',
    calendar: '<rect x="3" y="5" width="18" height="16" rx="3"/><path d="M3 10h18M8 3v4M16 3v4"/>',
    "arrow-right": '<path d="M5 12h14M13 6l6 6-6 6"/>',
    "arrow-left": '<path d="M19 12H5M11 6l-6 6 6 6"/>',
    user: '<circle cx="12" cy="8" r="4"/><path d="M4 21c0-4 3.6-6.5 8-6.5s8 2.5 8 6.5"/>',
    users: '<circle cx="9" cy="8" r="3.5"/><path d="M2 20c0-3.5 3.1-5.5 7-5.5s7 2 7 5.5"/><path d="M17 5.2a3.5 3.5 0 0 1 0 6.6M18 14.6c2.4.6 4 2.4 4 5.4"/>',
    message: '<path d="M21 11.5a8.5 8.5 0 0 1-8.5 8.5H8l-4 3v-4.6A8.5 8.5 0 1 1 21 11.5Z"/><path d="M8.5 11h7M8.5 14.5h4"/>',
    plus: '<path d="M12 5v14M5 12h14"/>',
    home: '<path d="M3 10.5 12 3l9 7.5V21H3z"/><path d="M9.5 21v-6h5v6"/>',
    grid: '<rect x="3" y="3" width="7" height="7" rx="2"/><rect x="14" y="3" width="7" height="7" rx="2"/><rect x="3" y="14" width="7" height="7" rx="2"/><rect x="14" y="14" width="7" height="7" rx="2"/>',
    bag: '<path d="M5 8h14l1 13H4L5 8Z"/><path d="M9 8V6a3 3 0 0 1 6 0v2"/>',
    laptop: '<rect x="3" y="5" width="18" height="12" rx="2"/><path d="M2 20h20"/>',
    file: '<path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8Z"/><path d="M14 3v5h5M9 13h6M9 17h4"/>',
    shirt: '<path d="m8 3-3 2-2 4 3 2v10h12V11l3-2-2-4-3-2-2 2h-4L8 3Z"/>',
    watch: '<circle cx="12" cy="12" r="5"/><path d="M9 3h6M9 21h6"/>',
    box: '<path d="m3 8 9-5 9 5v8l-9 5-9-5z"/><path d="m3 8 9 5 9-5M12 13v8"/>',
    check: '<path d="m5 12 5 5L19 7"/>',
    menu: '<path d="M4 7h16M4 12h16M4 17h16"/>',
    close: '<path d="M6 6l12 12M18 6 6 18"/>',
    camera: '<path d="M4 8h3l1.5-2h7L17 8h3a1 1 0 0 1 1 1v10a1 1 0 0 1-1 1H4a1 1 0 0 1-1-1V9a1 1 0 0 1 1-1Z"/><circle cx="12" cy="13.5" r="3.5"/>',
    eye: '<path d="M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12Z"/><circle cx="12" cy="12" r="3"/>',
    "eye-off": '<path d="M3 3l18 18"/><path d="M10.6 6.2A10 10 0 0 1 12 6c6.4 0 10 6 10 6a17 17 0 0 1-3 3.6M6.3 7.5A17 17 0 0 0 2 12s3.6 6 10 6a9 9 0 0 0 3.2-.6"/><path d="M9.9 9.9a3 3 0 0 0 4.2 4.2"/>',
    bell: '<path d="M18 8a6 6 0 1 0-12 0c0 6-2 7-2 7h16s-2-1-2-7Z"/><path d="M10.5 20a2 2 0 0 0 3 0"/>',
    logout: '<path d="M14 4h4a1 1 0 0 1 1 1v14a1 1 0 0 1-1 1h-4"/><path d="M10 16l-4-4 4-4M6 12h9"/>',
    phone: '<path d="M6 3h3l2 5-2.5 1.5a12 12 0 0 0 6 6L16 13l5 2v3a2 2 0 0 1-2 2A16 16 0 0 1 4 5a2 2 0 0 1 2-2Z"/>',
    mail: '<rect x="3" y="5" width="18" height="14" rx="2"/><path d="m3 7 9 6 9-6"/>',
    "chevron-down": '<path d="m6 9 6 6 6-6"/>',
    "chevron-right": '<path d="m9 6 6 6-6 6"/>',
    clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3.5 2"/>',
    send: '<path d="M22 2 11 13"/><path d="m22 2-7 20-4-9-9-4Z"/>',
    shield: '<path d="M12 3l8 3v6c0 5-3.5 8.5-8 9-4.5-.5-8-4-8-9V6Z"/><path d="m9 12 2 2 4-4"/>',
    filter: '<path d="M3 6h18M7 12h10M10 18h4"/>',
    whatsapp: '<path d="M21 11.5A8.5 8.5 0 0 1 8.5 20L4 21l1-4.3A8.5 8.5 0 1 1 21 11.5Z"/><path d="M9.2 8.2c-.4 1.6 1.6 4.6 3.8 5.4 1 .4 2 .1 2.3-.6l.3-.9-1.7-.8-.7.7c-.7-.5-1.6-1.5-1.8-2.2l.7-.6-.6-1.6-.8.1c-.5 0-1.1.6-1.5 1.5Z"/>',
    sparkle: '<path d="M12 3l1.9 5.1L19 10l-5.1 1.9L12 17l-1.9-5.1L5 10l5.1-1.9z"/>',
    tag: '<path d="M3 12V4a1 1 0 0 1 1-1h8l9 9-9 9z"/><circle cx="7.5" cy="7.5" r="1.5"/>',
    bookmark: '<path d="M6 4h12v17l-6-4-6 4z"/>',
    book: '<path d="M4 5a2 2 0 0 1 2-2h13v18H6a2 2 0 0 1-2-2z"/><path d="M8 7h7"/>',
    key: '<circle cx="7.5" cy="15.5" r="4.5"/><path d="m11 12 9-9M17 6l3 3M14 9l2 2"/>',
    heart: '<path d="M12 20s-7-4.4-7-9a4 4 0 0 1 7-2.6A4 4 0 0 1 19 11c0 4.6-7 9-7 9Z"/>',
    wallet: '<rect x="3" y="6" width="18" height="13" rx="2"/><path d="M3 10h18M16 14h2"/>',
    trophy: '<path d="M8 4h8v5a4 4 0 0 1-8 0z"/><path d="M8 5H5a3 3 0 0 0 3 4M16 5h3a3 3 0 0 1-3 4M12 13v5M9 21h6"/>',
    "id-card": '<rect x="2" y="5" width="20" height="14" rx="2"/><circle cx="8" cy="11" r="2"/><path d="M5 16c.6-1.5 1.7-2.2 3-2.2s2.4.7 3 2.2M14 10h5M14 14h4"/>',
    more: '<circle cx="5" cy="12" r="1.4" fill="currentColor" stroke="none"/><circle cx="12" cy="12" r="1.4" fill="currentColor" stroke="none"/><circle cx="19" cy="12" r="1.4" fill="currentColor" stroke="none"/>',
    share: '<path d="M15 8V5l7 7-7 7v-3c-5 0-8.5 1.6-11 5 1-5.7 4.4-9.4 11-10Z"/>',
    edit: '<path d="M4 20h4L19 9l-4-4L4 16v4Z"/><path d="m13.5 6.5 4 4"/>',
    trash: '<path d="M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13"/><path d="M10 11v5M14 11v5"/>',
    reply: '<path d="M9 8 4 12l5 4"/><path d="M4 12h9a7 7 0 0 1 7 7v1"/>',
    copy: '<rect x="9" y="9" width="11" height="11" rx="2"/><path d="M5 15V5a2 2 0 0 1 2-2h8"/>',
    download: '<path d="M12 4v11M7 12l5 5 5-5"/><path d="M4 20h16"/>',
    lock: '<rect x="4" y="10" width="16" height="11" rx="2"/><path d="M8 10V7a4 4 0 0 1 8 0v3"/>',
    sliders: '<path d="M4 6h10M18 6h2M4 12h3M11 12h9M4 18h9M17 18h3"/><circle cx="16" cy="6" r="2"/><circle cx="9" cy="12" r="2"/><circle cx="15" cy="18" r="2"/>'
  };

  function icon(name) {
    var body = ICONS[name] || ICONS.box;
    return '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">' + body + "</svg>";
  }

  function hydrateIcons(root) {
    (root || document).querySelectorAll("[data-icon]").forEach(function (el) {
      if (el.dataset.iconDone) return;
      el.insertAdjacentHTML("afterbegin", icon(el.dataset.icon));
      el.dataset.iconDone = "1";
    });
  }

  function initNav() {
    var toggle = document.querySelector(".nav-toggle");
    var panel = document.getElementById("mobileNav");
    if (!toggle || !panel) return;
    toggle.addEventListener("click", function () {
      var open = panel.classList.toggle("is-open");
      toggle.setAttribute("aria-expanded", String(open));
      toggle.setAttribute("aria-label", open ? "Close menu" : "Open menu");
      toggle.innerHTML = icon(open ? "close" : "menu");
      hydrateIcons(toggle);
    });
  }

  function initPasswordToggles() {
    document.querySelectorAll("[data-toggle-password]").forEach(function (button) {
      button.addEventListener("click", function () {
        var input = document.getElementById(button.dataset.togglePassword);
        if (!input) return;
        var show = input.type === "password";
        input.type = show ? "text" : "password";
        button.innerHTML = icon(show ? "eye-off" : "eye");
        button.setAttribute("aria-label", show ? "Hide password" : "Show password");
      });
    });
  }

  function initUploads() {
    document.querySelectorAll("[data-upload]").forEach(function (wrap) {
      var input = wrap.querySelector('input[type="file"]');
      var preview = wrap.querySelector(".upload__preview");
      if (!input || !preview) return;
      input.addEventListener("change", function () {
        var file = input.files && input.files[0];
        if (!file) return;
        if (file.size > 5 * 1024 * 1024) {
          window.alert("That photo is larger than 5 MB. Choose a smaller image.");
          input.value = "";
          return;
        }
        // Read the file as a data URL. The Content Security Policy allows data:
        // images but blocks blob: URLs, so a blob preview would stay blank.
        var reader = new FileReader();
        reader.onload = function () {
          preview.innerHTML = "";
          var img = document.createElement("img");
          img.src = reader.result;
          img.alt = "Selected image preview";
          preview.appendChild(img);
        };
        reader.readAsDataURL(file);
      });
    });
  }

  function initTabs() {
    document.querySelectorAll("[data-tabs]").forEach(function (group) {
      var tabs = group.querySelectorAll(".tab");
      var panels = group.parentElement.querySelectorAll("[data-panel]");
      tabs.forEach(function (tab) {
        tab.addEventListener("click", function () {
          tabs.forEach(function (other) {
            other.classList.toggle("is-active", other === tab);
            other.setAttribute("aria-selected", String(other === tab));
          });
          panels.forEach(function (panel) {
            panel.hidden = panel.dataset.panel !== tab.dataset.tab;
          });
        });
      });
    });
  }

  function initConfirm() {
    document.querySelectorAll("form[data-confirm]").forEach(function (form) {
      form.addEventListener("submit", function (event) {
        if (!window.confirm(form.dataset.confirm || "Are you sure?")) {
          event.preventDefault();
        }
      });
    });
  }

  function initReportForm() {
    var category = document.querySelector("[data-report-category]");
    var type = document.querySelector("[data-report-type]");
    if (!category || !type) return;
    var options = Array.prototype.slice.call(type.querySelectorAll("option[data-category-id]")).map(function (option) {
      return { value: option.value, label: option.textContent, category: option.dataset.categoryId };
    });
    function sync(reset) {
      var selected = category.options[category.selectedIndex];
      var categoryId = selected ? selected.dataset.categoryId : "";
      var current = type.value;
      type.innerHTML = '<option value="" disabled>Select the item type</option>';
      options.forEach(function (option) {
        if (categoryId && option.category !== categoryId) return;
        var element = document.createElement("option");
        element.value = option.value;
        element.textContent = option.label;
        type.appendChild(element);
      });
      if (!reset && options.some(function (option) { return option.value === current && option.category === categoryId; })) {
        type.value = current;
      } else {
        type.value = "";
      }
    }
    category.addEventListener("change", function () { sync(true); });
    sync(false);
  }

  function initFilters() {
    document.querySelectorAll(".filters-panel select").forEach(function (select) {
      select.addEventListener("change", function () {
        var form = select.closest("form");
        if (form) form.submit();
      });
    });
  }

  function initSelectFields() {
    document.querySelectorAll("[data-select-on-focus]").forEach(function (input) {
      input.addEventListener("focus", function () { input.select(); });
      input.addEventListener("click", function () { input.select(); });
    });
  }

  function updateBadge(id, delta) {
    var badge = document.getElementById(id);
    if (!badge) return;
    if (delta === "reset") {
      badge.textContent = "0";
      badge.hidden = true;
      return;
    }
    badge.textContent = String((Number(badge.textContent) || 0) + delta);
    badge.hidden = false;
  }

  function previewRow(payload) {
    var row = document.querySelector('[data-convo-id="' + payload.conversation_id + '"]');
    if (!row) return;
    var text = row.querySelector("[data-convo-text]");
    var time = row.querySelector("[data-convo-time]");
    if (text) text.textContent = payload.photo ? "Photo" : (payload.body || "New message");
    if (time) time.textContent = "just now";
  }

  function fetchHTML(url) {
    return window.fetch(url, { headers: { "X-Requested-With": "fetch" }, credentials: "same-origin" })
      .then(function (res) { return res.ok ? res.text() : ""; });
  }

  function addPost(id) {
    var feed = document.getElementById("postFeed");
    if (!feed || feed.dataset.page !== "1") return;
    if (document.getElementById("post-" + id)) return;
    fetchHTML("/post/" + id + "/card").then(function (html) {
      if (!html) return;
      if (document.getElementById("post-" + id)) return;
      var box = document.createElement("div");
      box.innerHTML = html.trim();
      var card = box.firstElementChild;
      if (!card) return;
      var feedKind = feed.dataset.feed || "all";
      if (feedKind !== "all" && card.dataset.kind !== feedKind) return;
      if (String(card.dataset.author) === String(document.body.dataset.student)) return;
      var empty = feed.querySelector(".card--pad");
      if (empty) empty.remove();
      hydrateIcons(card);
      card.classList.add("is-new");
      feed.insertBefore(card, feed.firstChild);
    });
  }

  function refreshPost(id) {
    var current = document.getElementById("post-" + id);
    if (!current) return;
    fetchHTML("/post/" + id + "/card").then(function (html) {
      if (!html) return;
      var box = document.createElement("div");
      box.innerHTML = html.trim();
      var card = box.firstElementChild;
      var target = document.getElementById("post-" + id);
      if (!card || !target) return;
      hydrateIcons(card);
      target.replaceWith(card);
    });
  }

  function removePost(id) {
    document.querySelectorAll("#post-" + id).forEach(function (node) { node.remove(); });
  }

  function addComment(reportId, commentId) {
    var sections = document.querySelectorAll(
      '#comments-' + reportId + ', #comments[data-report-id="' + reportId + '"]'
    );
    sections.forEach(function (section) {
      if (section.querySelector('[data-comment-id="' + commentId + '"]')) return;
      fetchHTML("/comment/" + commentId + "/card").then(function (html) {
        if (!html || section.querySelector('[data-comment-id="' + commentId + '"]')) return;
        var box = document.createElement("div");
        box.innerHTML = html.trim();
        var row = box.firstElementChild;
        if (!row) return;
        hydrateIcons(row);
        var anchor = section.querySelector(".comment-form, .post__login-comment, .comment-form--detail");
        if (anchor) section.insertBefore(row, anchor);
        else section.appendChild(row);
      });
    });
  }

  function removeComment(commentId) {
    document.querySelectorAll('[data-comment-id="' + commentId + '"]').forEach(function (node) { node.remove(); });
  }

  function initRealtime() {
    if (!window.io) return;
    var me = Number(document.body.dataset.student || 0);
    if (!me) return;
    var socket = window.io({ withCredentials: true });
    window.campusSocket = socket;

    socket.on("new_message", function (payload) {
      if (!payload || Number(payload.sender_id) === me) return;
      var chatBody = document.getElementById("chatBody");
      var reading = chatBody && Number(chatBody.dataset.conversation) === Number(payload.conversation_id);
      if (!reading) updateBadge("headerMessageCount", 1);
      previewRow(payload);
    });
    socket.on("message_preview", previewRow);
    socket.on("notification_badge", function (payload) {
      if (!payload || !payload.notifications) return;
      updateBadge("headerNotificationCount", 1);
    });
    socket.on("new_post", function (payload) { if (payload) addPost(payload.id); });
    socket.on("post_changed", function (payload) { if (payload) refreshPost(payload.id); });
    socket.on("post_removed", function (payload) { if (payload) removePost(payload.id); });
    socket.on("new_comment", function (payload) {
      if (payload) addComment(payload.report_id, payload.comment_id);
    });
    socket.on("comment_removed", function (payload) {
      if (payload) removeComment(payload.comment_id);
    });
  }

  function initChat() {
    var shell = document.getElementById("chatShell");
    var form = document.getElementById("chatForm");
    if (!shell) return;
    var body = document.getElementById("chatBody");
    var input = document.getElementById("chatInput");
    var search = document.querySelector("[data-convo-search]");
    var back = document.getElementById("chatBack");
    var imageInput = document.getElementById("chatImage");
    var attach = document.querySelector(".chat-attach");
    var previewBox = document.getElementById("chatPhotoPreview");
    var previewThumb = document.getElementById("chatPhotoThumb");
    var previewName = document.getElementById("chatPhotoName");
    var previewSize = document.getElementById("chatPhotoSize");
    var previewRemove = document.getElementById("chatPhotoRemove");
    var replyBox = document.getElementById("chatReply");
    var replyName = document.getElementById("chatReplyName");
    var replyText = document.getElementById("chatReplyText");
    var replyCancel = document.getElementById("chatReplyCancel");
    var replyInput = document.getElementById("chatReplyTo");
    var cardBase = ((body && body.dataset.cardBase) || "/messages/message/0").replace(/\/0$/, "/");

    if (search) {
      search.addEventListener("input", function () {
        var q = search.value.toLowerCase();
        document.querySelectorAll("[data-convo-row]").forEach(function (row) {
          row.hidden = q.length > 0 && (row.dataset.name || "").indexOf(q) === -1;
        });
      });
    }
    if (back) back.addEventListener("click", function () { shell.classList.remove("chat--open"); });
    if (body) body.scrollTop = body.scrollHeight;

    if (!form || !body || !input) return;
    var conversationId = Number(body.dataset.conversation);
    var me = Number(body.dataset.me);
    var socket = window.campusSocket || null;

    function scrollDown() { body.scrollTop = body.scrollHeight; }

    function fileSize(bytes) {
      if (bytes >= 1024 * 1024) return (bytes / (1024 * 1024)).toFixed(1) + " MB";
      return Math.max(1, Math.round(bytes / 1024)) + " KB";
    }

    function clearPhoto() {
      if (imageInput) imageInput.value = "";
      if (previewThumb) previewThumb.removeAttribute("src");
      if (previewBox) previewBox.hidden = true;
      if (attach) {
        attach.classList.remove("is-ready");
        attach.title = "Add a photo";
      }
    }

    function showPhoto() {
      var file = imageInput && imageInput.files && imageInput.files[0];
      if (!file) { clearPhoto(); return; }
      if (file.size > 5 * 1024 * 1024) {
        window.alert("That photo is larger than 5 MB. Choose a smaller image.");
        clearPhoto();
        return;
      }
      if (previewThumb) {
        // A data URL works with the image policy. A blob: URL stays blank.
        var reader = new FileReader();
        reader.onload = function () { previewThumb.src = reader.result; };
        reader.readAsDataURL(file);
      }
      if (previewName) previewName.textContent = file.name;
      if (previewSize) previewSize.textContent = fileSize(file.size) + " · Photo ready, press Enter to send";
      if (previewBox) previewBox.hidden = false;
      if (attach) {
        attach.classList.add("is-ready");
        attach.title = "Photo selected: " + file.name;
      }
    }

    function append(message) {
      if (!message || Number(message.conversation_id) !== conversationId) return;
      if (body.querySelector('[data-message-id="' + message.id + '"]')) return;
      fetchHTML(cardBase + message.id).then(function (html) {
        if (!html) return;
        if (body.querySelector('[data-message-id="' + message.id + '"]')) return;
        var box = document.createElement("div");
        box.innerHTML = html.trim();
        var row = box.firstElementChild;
        if (!row) return;
        hydrateIcons(row);
        var empty = body.querySelector(".chat-empty");
        if (empty) empty.remove();
        body.appendChild(row);
        scrollDown();
      });
    }

    function replySnippet(row) {
      if (!row || row.classList.contains("msg--deleted")) return "This message was deleted";
      return row.dataset.body || "Photo";
    }

    function setReply(row) {
      if (!row || !replyBox || !replyInput) return;
      replyInput.value = row.dataset.messageId;
      if (replyName) {
        replyName.textContent = String(row.dataset.author) === String(me)
          ? "You"
          : (row.dataset.sender || "Reply");
      }
      if (replyText) replyText.textContent = replySnippet(row);
      replyBox.hidden = false;
      scrollDown();
      if (input) input.focus();
    }

    function clearReply() {
      if (replyInput) replyInput.value = "";
      if (replyText) replyText.textContent = "";
      if (replyBox) replyBox.hidden = true;
    }

    function refreshMessage(id) {
      var node = body.querySelector('[data-message-id="' + id + '"]');
      if (!node) return;
      fetchHTML(cardBase + id).then(function (html) {
        if (!html) return;
        var box = document.createElement("div");
        box.innerHTML = html.trim();
        var fresh = box.firstElementChild;
        var old = body.querySelector('[data-message-id="' + id + '"]');
        if (!fresh || !old) return;
        hydrateIcons(fresh);
        old.replaceWith(fresh);
      });
    }

    function csrfToken() {
      var field = form && form.querySelector('input[name="csrf_token"]');
      return field ? field.value : "";
    }

    function markRead() {
      // The chat is open, so a new message is already seen. Tell the server.
      var payload = new FormData();
      payload.append("csrf_token", csrfToken());
      window.fetch("/messages/" + conversationId + "/read", {
        method: "POST",
        body: payload,
        headers: { "X-Chat": "1" },
        credentials: "same-origin"
      }).catch(function () {});
    }

    function postChange(id, action, data) {
      var payload = new FormData();
      payload.append("csrf_token", csrfToken());
      Object.keys(data || {}).forEach(function (key) { payload.append(key, data[key]); });
      return window.fetch("/messages/" + id + "/" + action, {
        method: "POST",
        body: payload,
        headers: { "X-Chat": "1" },
        credentials: "same-origin"
      })
        .then(function (res) {
          return res.json().catch(function () {
            return { ok: false, error: "The change was not saved. Try again." };
          });
        })
        .catch(function () {
          return { ok: false, error: "The change was not saved. Check your connection." };
        });
    }

    function startEdit(row) {
      if (!row || row.querySelector(".msg__edit")) return;
      var bubble = row.querySelector(".msg__bubble");
      if (!bubble) return;
      var box = document.createElement("div");
      box.className = "msg__edit";
      var area = document.createElement("textarea");
      area.rows = 2;
      area.maxLength = 2000;
      area.value = row.dataset.body || "";
      var actions = document.createElement("div");
      actions.className = "msg__edit-actions";
      actions.innerHTML = '<button type="button" class="btn btn--ghost btn--sm" data-cancel>Cancel</button>' +
        '<button type="button" class="btn btn--primary btn--sm" data-save>Save</button>';
      box.appendChild(area);
      box.appendChild(actions);
      bubble.hidden = true;
      bubble.after(box);
      area.focus();
      area.setSelectionRange(area.value.length, area.value.length);
      actions.querySelector("[data-cancel]").addEventListener("click", function () {
        box.remove();
        bubble.hidden = false;
      });
      actions.querySelector("[data-save]").addEventListener("click", function () {
        var text = area.value.trim();
        if (!text) { area.focus(); return; }
        postChange(row.dataset.messageId, "edit", { body: text }).then(function (result) {
          if (!result || !result.ok) {
            setHint((result && result.error) || "The change was not saved.");
            return;
          }
          box.remove();
          bubble.hidden = false;
          refreshMessage(row.dataset.messageId);
        });
      });
    }

    function copyMessage(row) {
      var text = row ? (row.dataset.body || "") : "";
      if (!text) return;
      copyText(text).then(
        function () { setHint("Message copied."); },
        function () { setHint("The message was not copied. Select the text and copy it."); }
      );
    }

    function openPhoto(row) {
      var href = row ? (row.dataset.image || "") : "";
      if (!href) return;
      window.open(href, "_blank", "noopener");
    }

    function savePhoto(row) {
      var href = row ? (row.dataset.image || "") : "";
      if (!href) return;
      var link = document.createElement("a");
      link.href = href;
      link.download = (href.split("/").pop() || "photo").split("?")[0];
      document.body.appendChild(link);
      link.click();
      link.remove();
      setHint("The photo is saved to your downloads.");
    }

    function deleteForMe(row) {
      if (!row) return;
      postChange(row.dataset.messageId, "delete", { scope: "me" }).then(function (result) {
        if (!result || !result.ok) {
          setHint((result && result.error) || "The message was not deleted.");
          return;
        }
        if (row.parentNode) row.remove();
        setHint("Deleted for you. The other student still sees it.");
      });
    }

    function deleteForEveryone(row) {
      if (!row) return;
      var photo = row.dataset.hasImage && !row.dataset.body;
      var question = photo
        ? "Delete this photo for both of you?"
        : "Delete this message for both of you?";
      if (!window.confirm(question)) return;
      postChange(row.dataset.messageId, "delete", { scope: "all" }).then(function (result) {
        if (!result || !result.ok) {
          setHint((result && result.error) || "The message was not deleted.");
          return;
        }
        refreshMessage(row.dataset.messageId);
        setHint("Deleted for everyone.");
      });
    }

    var msgMenu = null;
    var menuPoint = { x: 0, y: 0 };
    var menuSwappedAt = 0;

    function closeMenu() {
      if (msgMenu) { msgMenu.remove(); msgMenu = null; }
    }

    function placeMenu(x, y) {
      if (!msgMenu) return;
      var rect = msgMenu.getBoundingClientRect();
      msgMenu.style.left = Math.max(8, Math.min(x, window.innerWidth - rect.width - 8)) + "px";
      msgMenu.style.top = Math.max(8, Math.min(y, window.innerHeight - rect.height - 8)) + "px";
    }

    function menuButton(act, iconName, label, danger) {
      return '<button type="button" role="menuitem" data-act="' + act + '"' +
        (danger ? ' class="is-danger"' : "") + ">" + icon(iconName) + "<span>" + label + "</span></button>";
    }

    function buildMenu(row) {
      var mine = String(row.dataset.author) === String(me);
      var deleted = row.classList.contains("msg--deleted");
      var hasText = !!row.dataset.body;
      var hasPhoto = !!row.dataset.image;
      var html = menuButton("reply", "reply", "Reply", false);
      if (!deleted && hasText) html += menuButton("copy", "copy", "Copy text", false);
      if (!deleted && hasPhoto) {
        html += menuButton("open", "eye", "Open photo", false);
        html += menuButton("save", "download", "Save photo", false);
      }
      if (mine && !deleted && hasText) html += menuButton("edit", "edit", "Edit", false);
      if (!deleted) {
        html += menuButton("delete", "trash", mine ? "Delete" : "Delete for me", true);
      }
      return html;
    }

    function openMenu(row, x, y) {
      closeMenu();
      if (!row) return;
      menuPoint = { x: x, y: y };
      msgMenu = document.createElement("div");
      msgMenu.className = "msg-menu";
      msgMenu.setAttribute("role", "menu");
      msgMenu.innerHTML = buildMenu(row);
      document.body.appendChild(msgMenu);
      placeMenu(x, y);
      msgMenu.querySelectorAll("[data-act]").forEach(function (button) {
        button.addEventListener("click", function (event) {
          // The menu is replaced below, so the old button must not reach the
          // document click handler that closes the menu.
          event.stopPropagation();
          var act = button.dataset.act;
          if (act === "delete") {
            // The other student can only remove it from their own view.
            if (String(row.dataset.author) !== String(me)) {
              closeMenu();
              deleteForMe(row);
              return;
            }
            openDeleteChoices(row);
            return;
          }
          closeMenu();
          if (act === "reply") setReply(row);
          else if (act === "copy") copyMessage(row);
          else if (act === "open") openPhoto(row);
          else if (act === "save") savePhoto(row);
          else if (act === "edit") startEdit(row);
        });
      });
    }

    // WhatsApp style: the sender chooses "for me" or "for everyone".
    function openDeleteChoices(row) {
      if (!msgMenu) { openMenu(row, menuPoint.x || 24, menuPoint.y || 80); }
      if (!msgMenu) return;
      var mine = String(row.dataset.author) === String(me);
      var photo = row.dataset.hasImage && !row.dataset.body;
      var html = '<p class="msg-menu__title">Delete ' + (photo ? "photo" : "message") + " for…</p>";
      html += menuButton("me", "user", "Delete for me", false);
      if (mine) html += menuButton("all", "trash", "Delete for everyone", true);
      html += menuButton("cancel", "close", "Cancel", false);
      msgMenu.innerHTML = html;
      menuSwappedAt = Date.now();
      placeMenu(menuPoint.x, menuPoint.y);
      msgMenu.querySelectorAll("[data-act]").forEach(function (button) {
        button.addEventListener("click", function (event) {
          event.stopPropagation();
          var act = button.dataset.act;
          closeMenu();
          if (act === "me") deleteForMe(row);
          else if (act === "all") deleteForEveryone(row);
        });
      });
    }

    var press = null;
    var pressTimer = null;
    var suppressClick = false;

    function cancelPress() {
      if (pressTimer) { window.clearTimeout(pressTimer); pressTimer = null; }
    }

    body.addEventListener("contextmenu", function (event) {
      var row = event.target.closest("[data-message-id]");
      if (!row) return;
      event.preventDefault();
      openMenu(row, event.clientX, event.clientY);
    });

    body.addEventListener("dblclick", function (event) {
      var row = event.target.closest("[data-message-id]");
      if (!row) return;
      event.preventDefault();
      var rect = row.getBoundingClientRect();
      openMenu(row, rect.left + 16, rect.bottom - 6);
    });

    body.addEventListener("pointerdown", function (event) {
      var row = event.target.closest("[data-message-id]");
      if (!row || event.button === 2) return;
      press = { x: event.clientX, y: event.clientY, row: row, moved: false };
      if (event.pointerType === "touch") {
        cancelPress();
        pressTimer = window.setTimeout(function () {
          if (press && !press.moved) {
            openMenu(press.row, press.x, press.y);
            press = null;
            suppressClick = true;
          }
        }, 550);
      }
    });

    body.addEventListener("pointermove", function (event) {
      if (!press) return;
      var dx = event.clientX - press.x;
      var dy = event.clientY - press.y;
      if (Math.abs(dx) > 8 || Math.abs(dy) > 8) press.moved = true;
      if (event.pointerType !== "touch" || dx <= 0 || Math.abs(dx) <= Math.abs(dy)) return;
      cancelPress();
      press.row.classList.add("is-swiping");
      press.row.style.transform = "translateX(" + Math.min(dx, 84) + "px)";
    });

    function endPress(event) {
      cancelPress();
      if (!press) return;
      var row = press.row;
      var dx = event.clientX - press.x;
      row.classList.remove("is-swiping");
      row.style.transform = "";
      if (event.pointerType === "touch" && dx > 60) {
        suppressClick = true;
        setReply(row);
      }
      press = null;
    }

    body.addEventListener("pointerup", endPress);
    body.addEventListener("pointercancel", function () {
      cancelPress();
      if (press) {
        press.row.classList.remove("is-swiping");
        press.row.style.transform = "";
        press = null;
      }
    });
    body.addEventListener("click", function (event) {
      if (!suppressClick) return;
      suppressClick = false;
      // A tap on the open menu must still work after a long press.
      if (msgMenu && msgMenu.contains(event.target)) return;
      event.preventDefault();
      event.stopPropagation();
    }, true);
    document.addEventListener("click", function (event) {
      if (!msgMenu) return;
      // The Delete choice rebuilds the menu, so ignore the click that did it.
      if (Date.now() - menuSwappedAt < 400) return;
      if (!msgMenu.contains(event.target)) closeMenu();
    });
    document.addEventListener("keydown", function (event) {
      if (event.key === "Escape") closeMenu();
    });
    window.addEventListener("scroll", closeMenu, true);

    function setHint(text) {
      var hint = document.querySelector(".chat-hint");
      if (hint) hint.textContent = text;
    }

    function done() {
      input.value = "";
      input.style.height = "auto";
      clearPhoto();
      clearReply();
      setHint("Press Enter to send. Add a photo to help the other student check the item. Messages and photos are private.");
      input.focus();
    }

    function sendWithFile() {
      setHint("Sending your photo…");
      window.fetch(form.action, {
        method: "POST",
        body: new FormData(form),
        headers: { "X-Chat": "1" },
        credentials: "same-origin"
      })
        .then(function (res) {
          return res.json().catch(function () { return { ok: false, error: "The message was not sent. Try again." }; });
        })
        .then(function (result) {
          if (!result || !result.ok) {
            setHint((result && result.error) || "The message was not sent. Try again.");
            if (!result || !result.error) form.submit();
            return;
          }
          if (result.message) append(result.message);
          done();
        })
        .catch(function () {
          setHint("The message was not sent. Check your connection and try again.");
        });
    }

    function submit() {
      var text = input.value.trim();
      var hasPhoto = imageInput && imageInput.files && imageInput.files.length > 0;
      if (!hasPhoto && !text) return;
      if (hasPhoto) {
        sendWithFile();
        return;
      }
      if (socket && socket.connected) {
        socket.emit("send_message", {
          conversation_id: conversationId,
          body: text,
          reply_to: replyInput && replyInput.value ? Number(replyInput.value) : null
        });
        clearReply();
        input.value = "";
        input.style.height = "auto";
        input.focus();
      } else {
        form.submit();
      }
    }

    if (imageInput) imageInput.addEventListener("change", showPhoto);
    if (replyCancel) {
      replyCancel.addEventListener("click", function () {
        clearReply();
        if (input) input.focus();
      });
    }
    if (previewRemove) {
      previewRemove.addEventListener("click", function () {
        clearPhoto();
        setHint("Photo removed. Press Enter to send your message.");
        if (input) input.focus();
      });
    }

    input.addEventListener("keydown", function (event) {
      if (event.key === "Enter" && !event.shiftKey) {
        event.preventDefault();
        submit();
      }
    });
    input.addEventListener("input", function () {
      input.style.height = "auto";
      input.style.height = Math.min(input.scrollHeight, 120) + "px";
    });
    form.addEventListener("submit", function (event) {
      event.preventDefault();
      submit();
    });

    if (socket) {
      if (socket.connected) socket.emit("join_conversation", { conversation_id: conversationId });
      socket.on("connect", function () {
        socket.emit("join_conversation", { conversation_id: conversationId });
      });
      socket.on("new_message", function (payload) {
        append(payload);
        if (payload && Number(payload.sender_id) !== me) markRead();
      });
      socket.on("message_changed", function (payload) {
        if (payload) refreshMessage(payload.id);
      });
      socket.on("chat_error", function (data) {
        setHint((data && data.message) || "The message was not sent. Try again.");
      });
      socket.on("presence", function (data) {
        document.querySelectorAll('[data-presence="' + data.student_id + '"]').forEach(function (dot) {
          dot.hidden = !data.online;
        });
      });
      socket.on("disconnect", function () {
        setHint("You are offline. Messages will send when the page reconnects.");
      });
    }
  }

  function showToast(message) {
    var toast = document.getElementById("toast");
    if (!toast) return;
    toast.textContent = message;
    toast.hidden = false;
    window.clearTimeout(showToast.timer);
    showToast.timer = window.setTimeout(function () { toast.hidden = true; }, 2600);
  }

  function copyText(text) {
    function fallback() {
      var area = document.createElement("textarea");
      area.value = text;
      area.setAttribute("readonly", "");
      area.style.position = "fixed";
      area.style.opacity = "0";
      document.body.appendChild(area);
      area.select();
      var ok = false;
      try { ok = document.execCommand("copy"); } catch (error) { ok = false; }
      document.body.removeChild(area);
      return ok ? Promise.resolve() : Promise.reject(new Error("copy failed"));
    }
    if (navigator.clipboard && window.isSecureContext) {
      return navigator.clipboard.writeText(text).catch(fallback);
    }
    return fallback();
  }

  function initShare() {
    document.addEventListener("click", function (event) {
      var button = event.target.closest("[data-share]");
      if (!button) return;
      var url = button.dataset.share;
      copyText(url).then(function () {
        showToast("Link copied. Share it with another student.");
      }, function () {
        showToast("Could not copy the link. Copy the address from your browser.");
      });
    });
  }

  function initMenus() {
    document.addEventListener("click", function (event) {
      document.querySelectorAll("details[open]").forEach(function (details) {
        if (!details.contains(event.target)) details.removeAttribute("open");
      });
    });
  }

  function initComposer() {
    var modal = document.getElementById("composer");
    var form = document.getElementById("composerForm");
    if (!modal || !form) return;
    var radios = form.querySelectorAll('input[name="composer_kind"]');
    var category = form.querySelector("[data-composer-category]");
    var type = form.querySelector("[data-composer-type]");
    var typeOptions = type ? Array.prototype.slice.call(type.querySelectorAll("option[data-category-id]")).map(function (option) {
      return { value: option.value, label: option.textContent, category: option.dataset.categoryId };
    }) : [];

    function setKind(kind) {
      radios.forEach(function (radio) { radio.checked = radio.value === kind; });
      if (kind === "found" && form.dataset.actionFound) form.action = form.dataset.actionFound;
      if (kind === "lost" && form.dataset.actionLost) form.action = form.dataset.actionLost;
    }

    function syncTypes() {
      if (!category || !type) return;
      var selected = category.options[category.selectedIndex];
      var categoryId = selected ? selected.dataset.categoryId : "";
      type.innerHTML = '<option value="" selected disabled>Select the item type</option>';
      typeOptions.forEach(function (option) {
        if (categoryId && option.category !== categoryId) return;
        var element = document.createElement("option");
        element.value = option.value;
        element.textContent = option.label;
        type.appendChild(element);
      });
      type.value = "";
    }

    radios.forEach(function (radio) {
      radio.addEventListener("change", function () { if (radio.checked) setKind(radio.value); });
    });
    if (category) category.addEventListener("change", syncTypes);

    document.querySelectorAll("[data-open-composer]").forEach(function (button) {
      button.addEventListener("click", function () {
        setKind(button.dataset.kind === "found" ? "found" : "lost");
        if (typeof modal.showModal === "function") modal.showModal();
        else modal.setAttribute("open", "");
        var title = document.getElementById("composerTitleInput");
        if (title) window.setTimeout(function () { title.focus(); }, 60);
      });
    });

    modal.querySelectorAll("[data-close-composer]").forEach(function (button) {
      button.addEventListener("click", function () { modal.close(); });
    });
    modal.addEventListener("click", function (event) {
      if (event.target === modal) modal.close();
    });

    if (window.location.hash === "#create-post" || window.location.hash === "#composer") {
      window.setTimeout(function () {
        setKind("lost");
        if (typeof modal.showModal === "function" && !modal.open) modal.showModal();
      }, 150);
    }
  }

  function initImageViewer() {
    var viewer = null;
    var lastFocus = null;

    function close() {
      if (!viewer) return;
      viewer.remove();
      viewer = null;
      document.documentElement.classList.remove("is-viewing-image");
      if (lastFocus && typeof lastFocus.focus === "function") lastFocus.focus();
      lastFocus = null;
    }

    function open(src, alt) {
      if (!src) return;
      close();
      lastFocus = document.activeElement;
      viewer = document.createElement("div");
      viewer.className = "img-viewer";
      viewer.setAttribute("role", "dialog");
      viewer.setAttribute("aria-modal", "true");
      viewer.setAttribute("aria-label", "Full size image");
      var image = document.createElement("img");
      image.className = "img-viewer__img";
      image.src = src;
      image.alt = alt || "Image";
      var button = document.createElement("button");
      button.type = "button";
      button.className = "img-viewer__close";
      button.setAttribute("aria-label", "Close image");
      button.innerHTML = icon("close");
      button.addEventListener("click", close);
      viewer.appendChild(image);
      viewer.appendChild(button);
      viewer.addEventListener("click", function (event) {
        if (event.target === viewer) close();
      });
      document.body.appendChild(viewer);
      document.documentElement.classList.add("is-viewing-image");
      button.focus();
    }

    document.addEventListener("click", function (event) {
      var image = event.target.closest && event.target.closest("img[data-zoom]");
      if (!image) return;
      // The image sits inside a link on cards. Show the photo, do not follow the link.
      event.preventDefault();
      event.stopPropagation();
      open(image.dataset.zoom || image.currentSrc || image.src, image.alt);
    });

    document.addEventListener("keydown", function (event) {
      if (!viewer) return;
      if (event.key === "Escape" || event.key === "Esc") {
        event.preventDefault();
        close();
      }
    });
  }

  function initTheme() {
    var toggle = document.querySelector("[data-theme-toggle]");
    if (!toggle) return;
    var root = document.documentElement;
    var meta = document.querySelector('meta[name="theme-color"]');
    toggle.checked = root.getAttribute("data-theme") === "dark";
    toggle.addEventListener("change", function () {
      var dark = toggle.checked;
      if (dark) root.setAttribute("data-theme", "dark");
      else root.removeAttribute("data-theme");
      if (meta) meta.setAttribute("content", dark ? "#18191a" : "#1877F2");
      try { localStorage.setItem("campus-theme", dark ? "dark" : "light"); } catch (e) { }
    });
  }

  document.addEventListener("DOMContentLoaded", function () {
    hydrateIcons();
    initTheme();
    initImageViewer();
    initNav();
    initShare();
    initMenus();
    initComposer();
    initPasswordToggles();
    initUploads();
    initTabs();
    initConfirm();
    initReportForm();
    initFilters();
    initSelectFields();
    initRealtime();
    initChat();
  });
})();
