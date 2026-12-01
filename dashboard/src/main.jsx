import React, { useEffect, useState } from 'react';
import { createRoot } from 'react-dom/client';
import './style.css';

const dateFormat = new Intl.DateTimeFormat('zh-TW', { dateStyle: 'medium', timeStyle: 'short' });

async function getJson(url, signal) {
  const response = await fetch(url, { signal });
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || '無法讀取紀錄。');
  return data;
}

function App() {
  const [categories, setCategories] = useState({});
  const [category, setCategory] = useState('');
  const [date, setDate] = useState('');
  const [startTime, setStartTime] = useState('');
  const [endTime, setEndTime] = useState('');
  const [page, setPage] = useState(1);
  const [refresh, setRefresh] = useState(0);
  const [result, setResult] = useState(null);
  const [error, setError] = useState('');

  useEffect(() => {
    const controller = new AbortController();
    setResult(null);
    setError('');
    const query = new URLSearchParams({ page: String(page) });
    if (category) query.set('category', category);
    if (date) {
      const start = new Date(`${date}T${startTime || '00:00'}`);
      const before = new Date(`${date}T${endTime || '00:00'}`);
      if (endTime) {
        // Include all records in the selected ending minute.
        before.setTime(before.getTime() + 60000);
      } else {
        before.setDate(before.getDate() + 1);
      }
      if (!Number.isFinite(start.getTime()) || !Number.isFinite(before.getTime())
          || (startTime && endTime && startTime > endTime) || start >= before) {
        setError('請確認日期有效，且結束時間不早於開始時間。');
        return () => controller.abort();
      }
      query.set('start', start.toISOString());
      query.set('before', before.toISOString());
    }
    Promise.all([
      getJson('/api/categories', controller.signal),
      getJson('/api/alerts?' + query, controller.signal),
    ]).then(([labels, data]) => {
      if (controller.signal.aborted) return;
      setCategories(labels);
      setResult(data);
    }).catch((failure) => {
      if (!controller.signal.aborted) setError(failure.message);
    });
    return () => controller.abort();
  }, [page, category, refresh, date, startTime, endTime]);

  return (
    <main>
      <header>
        <h1>Discord 防詐警示紀錄</h1>
        <p>查看 Bot 已發出的提醒，並返回 Discord 原訊息。</p>
      </header>
      <section aria-label="警示紀錄">
        <div className="toolbar">
          <label>風險分類
            <select value={category} onChange={(event) => {
              setCategory(event.target.value);
              setPage(1);
            }}>
              <option value="">全部分類</option>
              {Object.entries(categories).map(([key, label]) =>
                <option key={key} value={key}>{label}</option>,
              )}
            </select>
          </label>
          <button onClick={() => setRefresh((value) => value + 1)}>重新整理</button>
        </div>
        <div className="time-filter">
          <label>日期{date ? '' : '（全部）'}
            <input type="date" value={date} onChange={(event) => {
              const nextDate = event.target.value;
              setDate(nextDate);
              if (!nextDate) {
                setStartTime('');
                setEndTime('');
              }
              setPage(1);
            }} />
          </label>
          <label>開始時間
            <input type="time" value={startTime} disabled={!date} onChange={(event) => {
              setStartTime(event.target.value);
              setPage(1);
            }} />
          </label>
          <label>結束時間
            <input type="time" value={endTime} disabled={!date} onChange={(event) => {
              setEndTime(event.target.value);
              setPage(1);
            }} />
          </label>
        </div>
        {error ? <p className="status error" role="alert">{error}</p> :
          !result ? <p className="status" role="status">載入紀錄中…</p> :
          result.items.length === 0 ? <p className="status">目前沒有符合條件的警示。</p> :
          <div className="table-scroll">
            <table>
              <thead><tr><th>風險分類</th><th>發送時間</th><th>來源</th></tr></thead>
              <tbody>
                {result.items.map((alert) => (
                  <tr key={alert.id}>
                    <td>{categories[alert.category] || alert.category}</td>
                    <td><time dateTime={alert.warnedAt}>{dateFormat.format(new Date(alert.warnedAt))}</time></td>
                    <td><a href={alert.messageUrl} target="_blank" rel="noreferrer">開啟 Discord</a></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>}
        {(page > 1 || result?.hasNext) && <nav aria-label="分頁">
          <button disabled={page === 1} onClick={() => setPage(page - 1)}>上一頁</button>
          <span>第 {page} 頁</span>
          <button disabled={!result?.hasNext} onClick={() => setPage(page + 1)}>下一頁</button>
        </nav>}
      </section>
    </main>
  );
}

createRoot(document.getElementById('root')).render(<App />);
