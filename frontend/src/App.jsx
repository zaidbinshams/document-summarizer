import { useEffect, useRef, useState } from "react";
import { askQuestion, extractDocument, summarize, wakeServer } from "./api";
import Questions from "./Questions";
import SlowNotice from "./SlowNotice";
import "./App.css";

const MAX_FILE_SIZE = 10 * 1024 * 1024;

const ALLOWED_TYPES = [
  "application/pdf",
  "image/jpeg",
  "image/png",
  "image/webp",
];

function App() {
  const [file, setFile] = useState(null);
  const latestFile = useRef(null);
  const [dragging, setDragging] = useState(false);
  const [loading, setLoading] = useState(false);
  const [message, setMessage] = useState("");
  const [summaryLength, setSummaryLength] = useState("medium");

  // What the server read from the file: { id, text }. The id is null when the
  // document is too long for questions.
  const [document, setDocument] = useState(null);
  const [result, setResult] = useState(null);
  const [suggestions, setSuggestions] = useState([]);

  // The questions asked so far, newest first.
  const [exchanges, setExchanges] = useState([]);
  const nextId = useRef(1);

  useEffect(() => {
    wakeServer();
  }, []);

  const handleFile = (selectedFile) => {
    // Changing the file now would show its name above another file's summary.
    if (!selectedFile || loading) return;

    if (!ALLOWED_TYPES.includes(selectedFile.type)) {
      setMessage("Please upload a PDF, JPG, PNG, or WEBP file.");
      return;
    }

    if (selectedFile.size > MAX_FILE_SIZE) {
      setMessage("File size must be less than 10 MB.");
      return;
    }

    setFile(selectedFile);
    latestFile.current = selectedFile;
    setMessage("");
    setDocument(null);
    setResult(null);
    setSuggestions([]);
    setExchanges([]);
  };

  const handleDrop = (e) => {
    e.preventDefault();
    setDragging(false);
    handleFile(e.dataTransfer.files[0]);
  };

  const uploadFile = async () => {
    const extracted = await extractDocument(file);
    const uploaded = { id: extracted.document_id, text: extracted.text };

    // Another file may have been chosen while this one was uploading.
    if (latestFile.current === file) setDocument(uploaded);

    return uploaded;
  };

  const handleSubmit = async () => {
    if (!file) {
      setMessage("Please select a document first.");
      return;
    }

    setLoading(true);
    setMessage("");

    try {
      // The text is kept, so another summary length needs no second upload.
      const { text } = document ?? (await uploadFile());
      const summary = await summarize(text, summaryLength);

      setResult(summary);
      setSuggestions((current) =>
        current.length > 0 ? current : summary.questions
      );
      setMessage(`Successfully processed ${file.name}`);
    } catch (error) {
      setMessage(error.message);
    } finally {
      setLoading(false);
    }
  };

  const updateExchange = (id, changes) => {
    setExchanges((current) =>
      current.map((exchange) =>
        exchange.id === id ? { ...exchange, ...changes } : exchange
      )
    );
  };

  const answerExchange = async (id, question, uploadFirst) => {
    try {
      const { id: documentId } = uploadFirst ? await uploadFile() : document;
      const { answer, citations } = await askQuestion(documentId, question);

      updateExchange(id, { loading: false, answer, citations });
    } catch (error) {
      updateExchange(id, {
        loading: false,
        error: error.message,
        expired: error.status === 404,
      });
    }
  };

  const handleAsk = (question) => {
    const id = nextId.current++;

    setExchanges((current) => [{ id, question, loading: true }, ...current]);
    answerExchange(id, question, false);
  };

  const handleRetry = ({ id, question, expired }) => {
    updateExchange(id, { loading: true, error: null });
    answerExchange(id, question, expired);
  };

  return (
    <div className="app">
      <div className="container">
        <header className="header">
          <h1>Document Summary Assistant</h1>

          <p className="subtitle">
            Upload a PDF or image and generate an AI-powered summary.
          </p>
        </header>

        <main>
          <div className="card">
            <div
              className={`upload-box ${dragging ? "dragging" : ""}`}
              onDragOver={(e) => {
                e.preventDefault();
                setDragging(true);
              }}
              onDragLeave={() => setDragging(false)}
              onDrop={handleDrop}
            >
              <p>Drag & drop your document here</p>
              <span>or</span>

              <label
                className={`browse-button ${loading ? "disabled" : ""}`}
              >
                Browse Files

                <input
                  type="file"
                  accept=".pdf,.jpg,.jpeg,.png,.webp"
                  className="visually-hidden"
                  disabled={loading}
                  onChange={(e) => {
                    handleFile(e.target.files[0]);
                    // Allows choosing the same file again.
                    e.target.value = "";
                  }}
                />
              </label>
            </div>

            {file && (
              <div className="file-info">
                <strong>Selected file:</strong> {file.name}
              </div>
            )}

            <div className="summary-options">
              <h3>Summary Length</h3>

              <div className="length-buttons">
                {["short", "medium", "long"].map((length) => (
                  <button
                    key={length}
                    className={
                      summaryLength === length ? "active" : ""
                    }
                    aria-pressed={summaryLength === length}
                    onClick={() => setSummaryLength(length)}
                    disabled={loading}
                  >
                    {length.charAt(0).toUpperCase() + length.slice(1)}
                  </button>
                ))}
              </div>
            </div>

            <button
              className="summarize-button"
              onClick={handleSubmit}
              disabled={loading}
            >
              {loading ? (
                <span className="loading">
                  <span className="spinner"></span>
                  Analyzing document...
                </span>
              ) : (
                "Generate Summary"
              )}
            </button>

            {loading && <SlowNotice />}

            <p className="message" role="status">
              {message}
            </p>
          </div>

          <div className="results">
            {result && (
              <>
                <section className="result-card">
                  <h2>Summary</h2>
                  <p>{result.summary}</p>
                </section>

                <section className="result-card">
                  <h2>Key Points</h2>

                  <ul>
                    {result.key_points.map((point, index) => (
                      <li key={index}>{point}</li>
                    ))}
                  </ul>
                </section>
              </>
            )}

            {/* Also shown when only the summary failed. */}
            {document?.id && (result || !loading) && (
              <Questions
                suggestions={suggestions}
                exchanges={exchanges}
                onAsk={handleAsk}
                onRetry={handleRetry}
              />
            )}

            {document && !document.id && result && (
              <section className="result-card">
                <h2>Ask a Question</h2>
                <p>
                  This document is too long for questions. You can still read
                  its summary.
                </p>
              </section>
            )}
          </div>
        </main>

        <footer className="footer">
          <span>Document Summary Assistant</span>

          <a
            href="https://github.com/zaidbinshams/document-summarizer"
            target="_blank"
            rel="noopener noreferrer"
          >
            View on GitHub
          </a>
        </footer>
      </div>
    </div>
  );
}

export default App;