import { useState } from "react";
import SlowNotice from "./SlowNotice";

function Questions({ suggestions, exchanges, onAsk, onRetry }) {
  const [question, setQuestion] = useState("");

  const waiting = exchanges.some((exchange) => exchange.loading);

  const handleSubmit = (e) => {
    e.preventDefault();

    if (waiting || !question.trim()) return;

    onAsk(question.trim());
    setQuestion("");
  };

  return (
    <section className="result-card">
      <h2>Ask a Question</h2>

      <form className="question-form" onSubmit={handleSubmit}>
        <label htmlFor="question">Your question about this document</label>

        <div className="question-row">
          <input
            id="question"
            type="text"
            autoComplete="off"
            maxLength={500}
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
          />

          <button type="submit" disabled={waiting || !question.trim()}>
            Ask
          </button>
        </div>
      </form>

      {suggestions.length > 0 && (
        <div className="suggestions">
          <h3>Try asking</h3>

          {suggestions.map((suggestion) => (
            <button
              key={suggestion}
              type="button"
              onClick={() => onAsk(suggestion)}
              disabled={waiting}
            >
              {suggestion}
            </button>
          ))}
        </div>
      )}

      <div className="exchanges" aria-live="polite">
        {exchanges.map((exchange) => (
          <Exchange
            key={exchange.id}
            exchange={exchange}
            onRetry={() => onRetry(exchange)}
            waiting={waiting}
          />
        ))}
      </div>
    </section>
  );
}

function Exchange({ exchange, onRetry, waiting }) {
  const { question, loading, error, expired, answer, citations } = exchange;

  return (
    <article className="exchange">
      <h3>{question}</h3>

      {loading && (
        <>
          <p className="loading">
            <span className="spinner"></span>
            Looking for the answer...
          </p>
          <SlowNotice />
        </>
      )}

      {error && (
        <>
          <p>{error}</p>

          <button
            type="button"
            className="small-button"
            onClick={onRetry}
            disabled={waiting}
          >
            {expired ? "Upload and ask again" : "Try again"}
          </button>
        </>
      )}

      {answer && <p>{answer}</p>}
      {citations?.length > 0 && <Citations citations={citations} />}
    </article>
  );
}

function Citations({ citations }) {
  const [openPage, setOpenPage] = useState(null);

  const pages = [...new Set(citations.map((citation) => citation.page))];
  const quotes = citations.filter((citation) => citation.page === openPage);

  return (
    <div className="citations">
      {pages.map((page) => (
        <button
          key={page}
          type="button"
          className="small-button"
          aria-expanded={openPage === page}
          onClick={() => setOpenPage(openPage === page ? null : page)}
        >
          Page {page}
        </button>
      ))}

      {quotes.map((citation) => (
        <blockquote key={citation.quote}>{citation.quote}</blockquote>
      ))}
    </div>
  );
}

export default Questions;
