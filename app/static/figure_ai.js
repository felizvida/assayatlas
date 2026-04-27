(() => {
  const reviewCard = document.querySelector("[data-ai-review-card]");
  if (!reviewCard) {
    return;
  }

  const trigger = reviewCard.querySelector("[data-ai-review-trigger]");
  const statusElement = reviewCard.querySelector("[data-ai-review-status]");
  const outputElement = reviewCard.querySelector("[data-ai-review-output]");
  const suggestionTargets = {
    legend: "caption_text",
    methods: "methods_text",
    results: "results_text",
  };

  function setStatus(message, state = "neutral") {
    if (!statusElement) {
      return;
    }
    statusElement.textContent = message;
    statusElement.dataset.state = state;
  }

  function clearOutput() {
    if (!outputElement) {
      return;
    }
    while (outputElement.firstChild) {
      outputElement.removeChild(outputElement.firstChild);
    }
  }

  function textNode(tagName, className, text) {
    const element = document.createElement(tagName);
    if (className) {
      element.className = className;
    }
    element.textContent = text || "";
    return element;
  }

  function editorStatusElement() {
    return document.querySelector('[data-inline-editor][data-editor-scope="figure"] [data-editor-status]');
  }

  function stageSuggestionInEditor(key, value) {
    const targetName = suggestionTargets[key];
    const target = targetName ? document.querySelector(`[data-inline-editor][data-editor-scope="figure"] [name="${targetName}"]`) : null;
    if (!target || !value) {
      setStatus("Unable to stage this suggestion in the editor.", "error");
      return;
    }

    target.value = value;
    target.dispatchEvent(new Event("input", { bubbles: true }));
    target.dispatchEvent(new Event("change", { bubbles: true }));

    const editorStatus = editorStatusElement();
    if (editorStatus) {
      editorStatus.textContent = `AI ${key} suggestion staged. Review it, then save the figure draft to persist.`;
      editorStatus.dataset.state = "progress";
    }

    target.focus();
    target.scrollIntoView({ behavior: "smooth", block: "center" });
    setStatus(`AI ${key} suggestion staged in the editor. Nothing is saved until you choose Save Figure Draft.`, "success");
  }

  async function copySuggestion(key, value) {
    if (!value) {
      setStatus(`No ${key} suggestion is available to copy.`, "error");
      return;
    }
    if (!navigator.clipboard) {
      setStatus("Clipboard access is not available in this browser. Use in editor is still available.", "error");
      return;
    }
    try {
      await navigator.clipboard.writeText(value);
      setStatus(`${key[0].toUpperCase()}${key.slice(1)} suggestion copied to clipboard.`, "success");
    } catch (error) {
      setStatus(error.message || "Unable to copy suggestion to clipboard.", "error");
    }
  }

  function renderScore(review) {
    const wrapper = document.createElement("div");
    wrapper.className = "ai-score-row";

    const score = textNode("strong", "ai-score", String(review.readiness_score ?? "0"));
    score.appendChild(textNode("span", "", "/100"));

    const copy = document.createElement("div");
    copy.appendChild(textNode("span", "ai-label", "Publication readiness"));
    copy.appendChild(textNode("p", "", review.summary));

    const verdict = textNode("span", `ai-verdict ai-verdict-${review.publication_verdict}`, (review.publication_verdict || "review").replaceAll("_", " "));

    wrapper.appendChild(score);
    wrapper.appendChild(copy);
    wrapper.appendChild(verdict);
    return wrapper;
  }

  function renderStrengths(strengths) {
    const list = document.createElement("div");
    list.className = "ai-chip-row";
    strengths.forEach((strength) => {
      list.appendChild(textNode("span", "ai-chip", strength));
    });
    return list;
  }

  function renderFindings(findings) {
    const section = document.createElement("div");
    section.className = "ai-review-section";
    section.appendChild(textNode("h3", "", "Review findings"));

    if (!findings.length) {
      section.appendChild(textNode("p", "muted", "No blocking review findings returned."));
      return section;
    }

    findings.forEach((finding) => {
      const item = document.createElement("article");
      item.className = `ai-finding ai-priority-${finding.priority}`;
      const heading = document.createElement("div");
      heading.className = "ai-finding-heading";
      heading.appendChild(textNode("span", "ai-finding-priority", finding.priority));
      heading.appendChild(textNode("strong", "", finding.title));
      item.appendChild(heading);
      item.appendChild(textNode("p", "", finding.detail));
      item.appendChild(textNode("p", "ai-recommendation", `Recommendation: ${finding.recommendation}`));
      item.appendChild(textNode("small", "", `${finding.category.replaceAll("_", " ")} · evidence: ${finding.evidence} · confidence ${(finding.confidence * 100).toFixed(0)}%`));
      section.appendChild(item);
    });

    return section;
  }

  function renderCopySuggestions(copySuggestions) {
    const section = document.createElement("div");
    section.className = "ai-review-section ai-copy-grid";
    section.appendChild(textNode("h3", "", "Drafting suggestions"));

    ["legend", "methods", "results"].forEach((key) => {
      const card = document.createElement("article");
      card.className = "ai-copy-card";
      card.appendChild(textNode("strong", "", key));
      const suggestion = copySuggestions[key] || "";
      card.appendChild(textNode("p", "", suggestion || "No rewrite suggested."));

      const actions = document.createElement("div");
      actions.className = "ai-copy-actions";
      const stageButton = textNode("button", "btn btn-primary ai-copy-action", "Use in editor");
      stageButton.type = "button";
      stageButton.disabled = !suggestion;
      stageButton.addEventListener("click", () => stageSuggestionInEditor(key, suggestion));

      const copyButton = textNode("button", "btn btn-secondary ai-copy-action", "Copy text");
      copyButton.type = "button";
      copyButton.disabled = !suggestion;
      copyButton.addEventListener("click", () => copySuggestion(key, suggestion));

      actions.appendChild(stageButton);
      actions.appendChild(copyButton);
      card.appendChild(actions);
      section.appendChild(card);
    });

    return section;
  }

  function renderChecklist(checklist) {
    const section = document.createElement("div");
    section.className = "ai-review-section";
    section.appendChild(textNode("h3", "", "Export checklist"));

    const list = document.createElement("div");
    list.className = "ai-checklist";
    checklist.forEach((item) => {
      const row = document.createElement("div");
      row.className = `ai-check ai-check-${item.status}`;
      row.appendChild(textNode("span", "", item.status));
      row.appendChild(textNode("strong", "", item.label));
      row.appendChild(textNode("p", "", item.note));
      list.appendChild(row);
    });
    section.appendChild(list);
    return section;
  }

  function renderReview(review) {
    clearOutput();
    outputElement.appendChild(renderScore(review));
    if (Array.isArray(review.strengths) && review.strengths.length) {
      outputElement.appendChild(renderStrengths(review.strengths));
    }
    outputElement.appendChild(renderFindings(Array.isArray(review.findings) ? review.findings : []));
    outputElement.appendChild(renderCopySuggestions(review.copy_suggestions || {}));
    outputElement.appendChild(renderChecklist(Array.isArray(review.export_checklist) ? review.export_checklist : []));

    const footnote = textNode(
      "p",
      "ai-footnote",
      `Generated ${review.reviewed_at || "just now"} with ${review.model || "configured model"}. Human review remains required before submission.`,
    );
    outputElement.appendChild(footnote);
  }

  async function requestReview() {
    if (!trigger) {
      return;
    }
    trigger.disabled = true;
    setStatus("Reviewing figure packet with AI...", "progress");
    clearOutput();
    outputElement.appendChild(textNode("p", "ai-empty-state", "Checking figure polish, export assets, statistics, biological meaning, and manuscript text."));

    try {
      const response = await fetch(trigger.dataset.endpoint, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
      });
      const payload = await response.json();
      if (!response.ok) {
        throw new Error(payload.error || "Unable to review this figure.");
      }
      renderReview(payload.review);
      setStatus("AI review ready. Suggestions are draft-only until you choose to apply them.", "success");
    } catch (error) {
      clearOutput();
      outputElement.appendChild(textNode("p", "ai-empty-state", error.message));
      setStatus(error.message, "error");
    } finally {
      trigger.disabled = false;
    }
  }

  trigger?.addEventListener("click", requestReview);
})();
