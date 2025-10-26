import { useState } from "react";

const PdfQuestions = () => {\n  const [maxQuestions, setMaxQuestions] = useState<number>(8);
  const [questions, setQuestions] = useState<string[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const onFile = async (e: React.ChangeEvent<HTMLInputElement>) => {
    setError(null);
    const file = e.target.files?.[0];
    if (!file) return;
    if (!file.name.toLowerCase().endsWith(".pdf")) {
      setError("Please upload a PDF file.");
      return;
    }
    setLoading(true);
    const fd = new FormData();
    fd.append("file", file);\n        fd.append("max_questions", String(maxQuestions));
    try {
      const res = await fetch("/api/extract-questions", {
        method: "POST",
        body: fd,
      });
      if (!res.ok) {
        const txt = await res.text();
        throw new Error(txt || "Server error");
      }
      const data = await res.json();
      setQuestions(data.questions || []);
    } catch (err: any) {
      setError(err.message || String(err));
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="container mx-auto p-8">
      <h2 className="text-2xl font-bold mb-4">Extract Questions from PDF</h2>
      <input type="file" accept="application/pdf" onChange={onFile} />
      {loading && <p>Processing PDF…</p>}
      {error && <p className="text-red-600">Error: {error}</p>}
      <div className="mt-4">
        {questions.length === 0 ? (
          <p className="text-muted-foreground">No questions found yet.</p>
        ) : (
          <ul className="list-disc pl-6">
            {questions.map((q,i) => <li key={i} className="mb-2">{q}</li>)}
          </ul>
        )}
      </div>
    </div>
  );
};

export default PdfQuestions;
