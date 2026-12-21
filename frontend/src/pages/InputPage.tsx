import { FormEvent, useState } from "react";
import { api } from "../api";
import { PageHeader, StatusBadge } from "../components/PageHeader";

export function InputPage() {
  const [title, setTitle] = useState("");
  const [idea, setIdea] = useState("");
  const [url, setUrl] = useState("");
  const [files, setFiles] = useState<File[]>([]);
  const [message, setMessage] = useState("");

  async function onSubmit(event: FormEvent) {
    event.preventDefault();
    setMessage("");
    try {
      if (!idea.trim() && !url.trim() && files.length === 0) {
        throw new Error("Add text, a URL, or at least one file.");
      }
      const project = await api.createProject(title || "Untitled source");
      if (idea.trim()) await api.addTextAsset(project.id, idea.trim());
      if (url.trim()) await api.addUrlAsset(project.id, url.trim());
      for (const file of files) await api.addFileAsset(project.id, file);
      let run = await api.startWorkflow(project.id);
      setMessage(`Saved project ${project.title}. Workflow is ${run.state}.`);
      for (let attempt = 0; attempt < 20 && !["awaiting_review", "failed"].includes(run.state); attempt += 1) {
        await new Promise((resolve) => setTimeout(resolve, 500));
        run = await api.workflowRun(run.id);
        setMessage(`Saved project ${project.title}. Workflow is ${run.state}.`);
      }
      const stepError = run.steps[0]?.error_message;
      setMessage(
        stepError
          ? `Saved project ${project.title}. Workflow failed: ${stepError}`
          : `Saved project ${project.title}. Workflow is ${run.state}. Open Research, Story, Production, or Review to inspect the result.`,
      );
    } catch (err) {
      setMessage(err instanceof Error ? err.message : "Could not save source.");
    }
  }

  return (
    <>
      <PageHeader
        title="Content Input Studio"
        description="Upload once. OAuth is only for adding a channel. Analysis, generation, and review can run before a channel is connected."
      />
      <form className="card stack" onSubmit={onSubmit}>
        <label>
          Project title
          <input value={title} onChange={(event) => setTitle(event.target.value)} placeholder="AI discussion raw footage" />
        </label>
        <label>
          Idea or script
          <textarea rows={5} value={idea} onChange={(event) => setIdea(event.target.value)} placeholder="Describe the idea, or paste a script." />
        </label>
        <label>
          URL or article
          <input value={url} onChange={(event) => setUrl(event.target.value)} placeholder="https://" />
        </label>
        <label>
          Files
          <input
            type="file"
            multiple
            accept="video/*,audio/*,image/*,.pdf,.txt,.md,.docx"
            onChange={(event) => setFiles(Array.from(event.target.files || []))}
          />
        </label>
        {files.length ? <p className="muted">{files.map((file) => file.name).join(", ")}</p> : null}
        <div className="row">
          <button className="btn" type="submit">Prepare source</button>
          <StatusBadge label="Saved by backend" tone="empty" />
        </div>
        {message ? <p className="muted">{message}</p> : null}
      </form>
      <section className="card" style={{ marginTop: 16 }}>
        <h2>Channel matching</h2>
        <p className="muted">Recommendations will appear here after analysis. You will be able to select channels manually, exclude unsuitable ones, and generate a different version per destination. Content is never sent to every connected account by default.</p>
        <div className="empty">Add a channel with OAuth before matching. Analysis, generation, and review do not need a connected channel.</div>
      </section>
    </>
  );
}
