(function () {
  "use strict";

  var chatApp = document.getElementById("chat-app");
  if (!chatApp) {
    return;
  }

  var chatUrl = chatApp.getAttribute("data-chat-url");
  var resetUrl = chatApp.getAttribute("data-reset-url");
  var maxLength = parseInt(chatApp.getAttribute("data-max-length") || "1000", 10);
  var avatarUrl = chatApp.getAttribute("data-avatar-url") || "";

  var messagesContainer = document.getElementById("chat-messages");
  var messagesInner = document.getElementById("chat-messages-inner");
  var welcomeScreen = document.getElementById("chat-welcome");
  var chatForm = document.getElementById("chat-form");
  var chatInput = document.getElementById("chat-input");
  var sendBtn = document.getElementById("send-btn");
  var stopBtn = document.getElementById("stop-btn");
  var newChatBtn = document.getElementById("new-chat-btn");
  var csrfInput = document.getElementById("csrf-token-input");

  var LOADING_PHRASES = [
    "Ummm",
    "Hmm",
    "Ahh",
    "Thinking",
    "Connecting the dots",
    "Good question"
  ];

  var FRIENDLY_NETWORK_ERROR =
    "Looks like the connection was interrupted. Please try again.";
  var FRIENDLY_API_ERROR =
    "Oops! My second brain seems to be having a little trouble. Try again in a moment.";

  var PURIFY_CONFIG = {
    ALLOWED_TAGS: [
      "p", "br", "strong", "b", "em", "i", "del",
      "h1", "h2", "h3", "h4", "h5", "h6",
      "ul", "ol", "li", "a", "code", "pre",
      "blockquote", "hr", "table", "thead", "tbody", "tr", "th", "td"
    ],
    ALLOWED_ATTR: ["href", "title", "target", "rel", "class"],
    ALLOW_DATA_ATTR: false
  };

  var markdownParser = null;
  if (window.marked && typeof window.marked.Marked === "function") {
    markdownParser = new window.marked.Marked({
      gfm: true,
      breaks: true
    });
  }

  if (window.DOMPurify && typeof window.DOMPurify.addHook === "function") {
    window.DOMPurify.addHook("afterSanitizeAttributes", function (node) {
      if (node.tagName === "A") {
        node.setAttribute("target", "_blank");
        node.setAttribute("rel", "noopener noreferrer");
      }
    });
  }

  function stabilizeStreamingMarkdown(rawText) {
    if (!rawText) {
      return "";
    }

    var lines = rawText.split("\n");
    var activeFence = null;

    for (var i = 0; i < lines.length; i++) {
      var trimmed = lines[i].trimStart();
      if (!activeFence) {
        var openMatch = trimmed.match(/^(`{3,}|~{3,})/);
        if (openMatch) {
          var marker = openMatch[1];
          // A fence on a single line only opens if it isn't closed inline on backticks
          if (marker[0] !== "`" || trimmed.indexOf("`", marker.length) === -1) {
            activeFence = marker;
          }
        }
      } else {
        var closeChar = activeFence[0];
        var closeRegex = new RegExp("^" + closeChar + "{" + activeFence.length + ",}\\s*$");
        if (closeRegex.test(trimmed)) {
          activeFence = null;
        }
      }
    }

    if (activeFence) {
      return rawText + "\n" + activeFence;
    }

    var lastNewlineIdx = rawText.lastIndexOf("\n");
    var tail = lastNewlineIdx === -1 ? rawText : rawText.slice(lastNewlineIdx + 1);
    var unescapedTail = tail.replace(/\\./g, "");

    var backtickMatches = unescapedTail.match(/`/g);
    if (backtickMatches && backtickMatches.length % 2 === 1) {
      return rawText + "`";
    }

    // Strip completed inline code spans before counting bold/italic markers
    var withoutInlineCode = unescapedTail.replace(/`[^`]*`/g, "");
    var boldMatches = withoutInlineCode.match(/\*\*/g);
    var suffix = "";

    if (boldMatches && boldMatches.length % 2 === 1) {
      var afterLastBold = withoutInlineCode.slice(withoutInlineCode.lastIndexOf("**") + 2);
      if (afterLastBold.trim().length > 0) {
        suffix += "**";
      }
    }

    var withoutBold = withoutInlineCode.replace(/\*\*/g, "");
    // Ignore a leading bullet "* " at the start of a list item line
    var inlineAst = withoutBold.replace(/^\s*\*\s+/, "");
    var starMatches = inlineAst.match(/\*/g);
    if (starMatches && starMatches.length % 2 === 1) {
      var afterLastStar = inlineAst.slice(inlineAst.lastIndexOf("*") + 1);
      if (afterLastStar.trim().length > 0 && !/\s$/.test(afterLastStar)) {
        suffix += "*";
      }
    }

    return suffix ? rawText + suffix : rawText;
  }

  function renderAssistantMarkdown(bubble, rawText, isIncompleteStream) {
    bubble.dataset.rawMarkdown = rawText;

    if (!markdownParser || !window.DOMPurify || typeof window.DOMPurify.sanitize !== "function") {
      bubble.textContent = rawText;
      return;
    }

    var source = isIncompleteStream ? stabilizeStreamingMarkdown(rawText) : rawText;
    var parsedHtml = markdownParser.parse(source);
    var cleanHtml = window.DOMPurify.sanitize(parsedHtml, PURIFY_CONFIG);
    bubble.innerHTML = cleanHtml;
  }

  var isStreaming = false;
  var activeController = null;
  var conversationEpoch = 0;
  var shouldAutoScroll = true;

  function getCookie(name) {
    var cookies = document.cookie ? document.cookie.split(";") : [];
    for (var i = 0; i < cookies.length; i++) {
      var part = cookies[i].trim();
      if (part.indexOf(name + "=") === 0) {
        return decodeURIComponent(part.slice(name.length + 1));
      }
    }
    return "";
  }

  function getCsrfToken() {
    if (csrfInput && csrfInput.value) {
      return csrfInput.value;
    }
    return getCookie("csrftoken");
  }

  function isNearBottom(el) {
    return el.scrollHeight - el.scrollTop - el.clientHeight <= 80;
  }

  function scrollToBottom(force) {
    if (!force && !shouldAutoScroll) {
      return;
    }
    messagesContainer.scrollTop = messagesContainer.scrollHeight;
  }

  messagesContainer.addEventListener("scroll", function () {
    shouldAutoScroll = isNearBottom(messagesContainer);
  });

  function autoResizeInput() {
    chatInput.style.height = "auto";
    chatInput.style.height = Math.min(chatInput.scrollHeight, 150) + "px";
  }

  function updateSendState() {
    var hasText = chatInput.value.trim().length > 0;
    sendBtn.disabled = isStreaming || !hasText;
  }

  function setStreamingState(streaming) {
    isStreaming = streaming;
    if (streaming) {
      sendBtn.setAttribute("hidden", "");
      stopBtn.removeAttribute("hidden");
    } else {
      stopBtn.setAttribute("hidden", "");
      sendBtn.removeAttribute("hidden");
    }
    updateSendState();
  }

  function hideWelcome() {
    if (welcomeScreen && !welcomeScreen.hasAttribute("hidden")) {
      welcomeScreen.setAttribute("hidden", "");
    }
  }

  function showWelcome() {
    if (welcomeScreen) {
      welcomeScreen.removeAttribute("hidden");
    }
  }

  function pickLoadingPhrase() {
    var idx = Math.floor(Math.random() * LOADING_PHRASES.length);
    return LOADING_PHRASES[idx];
  }

  function createSparkleIcon() {
    var svgNS = "http://www.w3.org/2000/svg";
    var svg = document.createElementNS(svgNS, "svg");
    svg.setAttribute("class", "icon-xs");
    svg.setAttribute("viewBox", "0 0 24 24");
    svg.setAttribute("fill", "none");
    svg.setAttribute("stroke", "currentColor");
    svg.setAttribute("stroke-width", "2");
    svg.setAttribute("stroke-linecap", "round");
    svg.setAttribute("stroke-linejoin", "round");
    svg.setAttribute("aria-hidden", "true");

    var path = document.createElementNS(svgNS, "path");
    path.setAttribute(
      "d",
      "m12 3-1.912 5.813a2 2 0 0 1-1.275 1.275L3 12l5.813 1.912a2 2 0 0 1 1.275 1.275L12 21l1.912-5.813a2 2 0 0 1 1.275-1.275L21 12l-5.813-1.912a2 2 0 0 1-1.275-1.275L12 3Z"
    );
    svg.appendChild(path);
    return svg;
  }

  function createCopyIcon() {
    var svgNS = "http://www.w3.org/2000/svg";
    var svg = document.createElementNS(svgNS, "svg");
    svg.setAttribute("class", "icon-xs");
    svg.setAttribute("viewBox", "0 0 24 24");
    svg.setAttribute("fill", "none");
    svg.setAttribute("stroke", "currentColor");
    svg.setAttribute("stroke-width", "2");
    svg.setAttribute("stroke-linecap", "round");
    svg.setAttribute("stroke-linejoin", "round");
    svg.setAttribute("aria-hidden", "true");

    var rect = document.createElementNS(svgNS, "rect");
    rect.setAttribute("width", "14");
    rect.setAttribute("height", "14");
    rect.setAttribute("x", "8");
    rect.setAttribute("y", "8");
    rect.setAttribute("rx", "2");
    rect.setAttribute("ry", "2");

    var path = document.createElementNS(svgNS, "path");
    path.setAttribute("d", "M4 16c-1.1 0-2-.9-2-2V4c0-1.1.9-2 2-2h10c1.1 0 2 .9 2 2");

    svg.appendChild(rect);
    svg.appendChild(path);
    return svg;
  }

  function wireCopyButton(button, getText) {
    button.addEventListener("click", function () {
      var text = getText();
      if (!text) {
        return;
      }
      var label = button.querySelector("span");
      function markCopied() {
        button.classList.add("is-copied");
        if (label) {
          label.textContent = "Copied";
        }
        window.setTimeout(function () {
          button.classList.remove("is-copied");
          if (label) {
            label.textContent = "Copy";
          }
        }, 1600);
      }

      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(text).then(markCopied).catch(function () {});
      } else {
        var helper = document.createElement("textarea");
        helper.value = text;
        helper.setAttribute("readonly", "");
        helper.style.position = "absolute";
        helper.style.left = "-9999px";
        document.body.appendChild(helper);
        helper.select();
        try {
          document.execCommand("copy");
          markCopied();
        } catch (err) {
          // Ignore copy failure.
        }
        document.body.removeChild(helper);
      }
    });
  }

  function appendUserMessage(text) {
    var row = document.createElement("div");
    row.className = "message-row message-row-user";

    var bubble = document.createElement("div");
    bubble.className = "message-bubble message-user";
    bubble.textContent = text;

    row.appendChild(bubble);
    messagesInner.appendChild(row);
    return row;
  }

  function createAssistantAvatar() {
    if (avatarUrl) {
      var img = document.createElement("img");
      img.src = avatarUrl;
      img.alt = "nishad.exe";
      img.className = "avatar-photo";
      return img;
    }
    return createSparkleIcon();
  }

  function appendAssistantPlaceholder() {
    var row = document.createElement("div");
    row.className = "message-row message-row-assistant is-streaming-row";

    var avatar = document.createElement("div");
    avatar.className = "message-avatar";
    avatar.appendChild(createAssistantAvatar());

    var wrap = document.createElement("div");
    wrap.className = "message-assistant-wrap";

    var meta = document.createElement("div");
    meta.className = "message-meta";
    var nameSpan = document.createElement("span");
    nameSpan.className = "mono";
    nameSpan.textContent = "nishad.exe";
    meta.appendChild(nameSpan);

    var bubble = document.createElement("div");
    bubble.className = "message-bubble message-assistant is-loading";

    var phraseSpan = document.createElement("span");
    phraseSpan.className = "loading-dots";
    phraseSpan.textContent = pickLoadingPhrase();
    bubble.appendChild(phraseSpan);

    var actions = document.createElement("div");
    actions.className = "message-actions";
    actions.setAttribute("hidden", "");

    var copyBtn = document.createElement("button");
    copyBtn.type = "button";
    copyBtn.className = "copy-btn";
    copyBtn.setAttribute("aria-label", "Copy response");
    copyBtn.appendChild(createCopyIcon());
    var copyLabel = document.createElement("span");
    copyLabel.textContent = "Copy";
    copyBtn.appendChild(copyLabel);
    wireCopyButton(copyBtn, function () {
      return bubble.dataset.rawMarkdown || bubble.textContent;
    });
    actions.appendChild(copyBtn);

    wrap.appendChild(meta);
    wrap.appendChild(bubble);
    wrap.appendChild(actions);

    row.appendChild(avatar);
    row.appendChild(wrap);
    messagesInner.appendChild(row);

    return {
      row: row,
      bubble: bubble,
      actions: actions
    };
  }

  // Render Markdown and wire copy buttons for messages rendered from session history
  var existingAssistantBubbles = messagesInner.querySelectorAll(
    '.message-assistant[data-raw-markdown-pending="true"]'
  );
  existingAssistantBubbles.forEach(function (bubble) {
    var rawMarkdown = bubble.textContent || "";
    bubble.removeAttribute("data-raw-markdown-pending");
    renderAssistantMarkdown(bubble, rawMarkdown, false);
  });

  var existingCopyBtns = messagesInner.querySelectorAll(".copy-btn");
  existingCopyBtns.forEach(function (btn) {
    var wrap = btn.closest(".message-assistant-wrap");
    var bubble = wrap ? wrap.querySelector(".message-bubble") : null;
    if (bubble) {
      wireCopyButton(btn, function () {
        return bubble.dataset.rawMarkdown || bubble.textContent;
      });
    }
  });

  function sendMessage(rawText) {
    var message = rawText.trim();
    if (!message || isStreaming) {
      return;
    }

    if (message.length > maxLength) {
      message = message.slice(0, maxLength);
    }

    hideWelcome();
    shouldAutoScroll = true;
    appendUserMessage(message);
    var assistant = appendAssistantPlaceholder();
    scrollToBottom(true);

    chatInput.value = "";
    autoResizeInput();

    var currentEpoch = conversationEpoch;
    var controller = new AbortController();
    activeController = controller;
    setStreamingState(true);

    var receivedAnyDelta = false;
    var receivedDone = false;
    var receivedErrorEvent = false;
    var fullText = "";
    var renderRafId = null;

    function cancelScheduledRender() {
      if (renderRafId !== null) {
        window.cancelAnimationFrame(renderRafId);
        renderRafId = null;
      }
    }

    function scheduleStreamRender() {
      if (renderRafId !== null) {
        return;
      }
      renderRafId = window.requestAnimationFrame(function () {
        renderRafId = null;
        if (currentEpoch !== conversationEpoch) {
          return;
        }
        renderAssistantMarkdown(assistant.bubble, fullText, true);
        scrollToBottom(false);
      });
    }

    function clearLoadingAndRenderFinal(text) {
      cancelScheduledRender();
      assistant.bubble.classList.remove("is-loading");
      renderAssistantMarkdown(assistant.bubble, text, false);
    }

    function showBubbleError(errText) {
      cancelScheduledRender();
      assistant.bubble.classList.remove("is-loading");
      assistant.bubble.classList.add("is-error");
      delete assistant.bubble.dataset.rawMarkdown;
      assistant.bubble.textContent = errText;
      assistant.actions.setAttribute("hidden", "");
    }

    function processNdjsonLine(line) {
      var trimmed = line.trim();
      if (!trimmed) {
        return;
      }
      var evt;
      try {
        evt = JSON.parse(trimmed);
      } catch (err) {
        return;
      }
      if (!evt || typeof evt !== "object") {
        return;
      }

      if (evt.type === "delta" && typeof evt.content === "string" && evt.content.length > 0) {
        if (!receivedAnyDelta) {
          receivedAnyDelta = true;
          assistant.bubble.classList.remove("is-loading");
          assistant.bubble.textContent = "";
        }
        fullText += evt.content;
        scheduleStreamRender();
      } else if (evt.type === "error") {
        receivedErrorEvent = true;
        var msg = typeof evt.message === "string" && evt.message ? evt.message : FRIENDLY_API_ERROR;
        if (receivedAnyDelta && fullText) {
          fullText += "\n\n" + msg;
          clearLoadingAndRenderFinal(fullText);
        } else {
          showBubbleError(msg);
        }
        scrollToBottom(false);
      } else if (evt.type === "done") {
        receivedDone = true;
        if (receivedAnyDelta && fullText) {
          clearLoadingAndRenderFinal(fullText);
          assistant.actions.removeAttribute("hidden");
          scrollToBottom(false);
        }
      }
    }

    fetch(chatUrl, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-CSRFToken": getCsrfToken()
      },
      body: JSON.stringify({ message: message }),
      signal: controller.signal
    })
      .then(function (response) {
        if (currentEpoch !== conversationEpoch) {
          return;
        }
        if (!response.ok) {
          return response
            .json()
            .catch(function () {
              return null;
            })
            .then(function (errData) {
              var msg =
                errData && typeof errData.error === "string"
                  ? errData.error
                  : FRIENDLY_API_ERROR;
              showBubbleError(msg);
              scrollToBottom(false);
            });
        }

        if (!response.body || typeof response.body.getReader !== "function") {
          return response.text().then(function (text) {
            if (currentEpoch !== conversationEpoch) {
              return;
            }
            text.split("\n").forEach(processNdjsonLine);
          });
        }

        var reader = response.body.getReader();
        var decoder = new TextDecoder("utf-8");
        var buffer = "";

        function pump() {
          return reader.read().then(function (result) {
            if (currentEpoch !== conversationEpoch) {
              return;
            }
            if (result.done) {
              var tail = decoder.decode();
              if (tail) {
                buffer += tail;
              }
              if (buffer.trim()) {
                buffer.split("\n").forEach(processNdjsonLine);
              }
              if (!receivedErrorEvent && !receivedDone) {
                if (receivedAnyDelta && fullText) {
                  clearLoadingAndRenderFinal(fullText);
                  assistant.actions.removeAttribute("hidden");
                } else {
                  showBubbleError(FRIENDLY_NETWORK_ERROR);
                }
              }
              return;
            }

            buffer += decoder.decode(result.value, { stream: true });
            var lines = buffer.split("\n");
            buffer = lines.pop();
            for (var i = 0; i < lines.length; i++) {
              processNdjsonLine(lines[i]);
            }
            return pump();
          });
        }

        return pump();
      })
      .catch(function (err) {
        if (currentEpoch !== conversationEpoch) {
          return;
        }
        if (err && err.name === "AbortError") {
          cancelScheduledRender();
          assistant.bubble.classList.remove("is-loading");
          if (receivedAnyDelta && fullText) {
            clearLoadingAndRenderFinal(fullText);
            assistant.actions.removeAttribute("hidden");
          } else {
            assistant.bubble.textContent = "Generation stopped.";
          }
          return;
        }
        if (!receivedAnyDelta) {
          showBubbleError(FRIENDLY_NETWORK_ERROR);
        }
      })
      .finally(function () {
        assistant.row.classList.remove("is-streaming-row");
        if (activeController === controller) {
          activeController = null;
        }
        if (currentEpoch === conversationEpoch) {
          setStreamingState(false);
          chatInput.focus();
        }
      });
  }

  chatForm.addEventListener("submit", function (event) {
    event.preventDefault();
    sendMessage(chatInput.value);
  });

  chatInput.addEventListener("input", function () {
    autoResizeInput();
    updateSendState();
  });

  chatInput.addEventListener("keydown", function (event) {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      if (!isStreaming && chatInput.value.trim().length > 0) {
        sendMessage(chatInput.value);
      }
    }
  });

  stopBtn.addEventListener("click", function () {
    if (activeController) {
      activeController.abort();
    }
  });

  // Suggested questions click-to-submit
  var suggestionButtons = document.querySelectorAll(".suggestion-chip");
  suggestionButtons.forEach(function (btn) {
    btn.addEventListener("click", function () {
      if (isStreaming) {
        return;
      }
      var question = btn.getAttribute("data-question") || btn.textContent || "";
      sendMessage(question);
    });
  });

  // New conversation reset
  newChatBtn.addEventListener("click", function () {
    conversationEpoch += 1;
    if (activeController) {
      activeController.abort();
      activeController = null;
    }
    setStreamingState(false);

    var rows = messagesInner.querySelectorAll(".message-row");
    rows.forEach(function (row) {
      row.remove();
    });
    showWelcome();
    shouldAutoScroll = true;

    fetch(resetUrl, {
      method: "POST",
      headers: {
        "X-CSRFToken": getCsrfToken()
      }
    }).catch(function () {
      // Even if network reset fails, UI is cleanly reset for user.
    });

    chatInput.value = "";
    autoResizeInput();
    updateSendState();
    chatInput.focus();
  });

  // Initial setup for prefilled ?q= question or existing session history
  autoResizeInput();
  updateSendState();
  if (messagesInner.querySelector(".message-row")) {
    scrollToBottom(true);
  }
  if (chatInput.value.trim().length > 0) {
    chatInput.focus();
    chatInput.setSelectionRange(chatInput.value.length, chatInput.value.length);
  }
})();
