import React, { useEffect, useMemo, useState } from "react";
import { Button, Header, Icon, Loader, Message, Pagination } from "semantic-ui-react";
import { i18next } from "@translations/i18next";
import { SnapshotApi } from "./SnapshotApi";

const PAGE_SIZE = 20;

// Styles live in assets/less/site/globals/site.overrides ("Record detail components").

/** "2026-03-10T16:01:00+00:00" -> { date: "2026-03-10", time: "16:01:00" } */
const splitDatetime = (value) => {
  const m = /^(\d{4}-\d{2}-\d{2})[T ](\d{2}:\d{2}:\d{2})/.exec(value ?? "");
  return m ? { date: m[1], time: m[2] } : { date: value ?? "–", time: null };
};

/** Helioprojective coordinates are in arcseconds. */
const fmtRange = (a, b) => (a == null || b == null ? "–" : `${a} → ${b}`);

export default function SnapshotList({ pid }) {
  const api = useMemo(() => new SnapshotApi(pid), [pid]);
  const [page, setPage] = useState(1);
  const [snapshots, setSnapshots] = useState({ items: [], total: 0 });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const getData = async () => {
    try {
      setLoading(true);
      setError(null);
      const response = await api.getSnapshots({ page, size: PAGE_SIZE });
      setSnapshots(response);
    } catch (e) {
      setError(e);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    getData();
  }, [api, page]);

  if (error) {
    return <Message negative>{i18next.t("Could not load snapshots.")}</Message>;
  }

  const totalPages = Math.max(1, Math.ceil(snapshots.total / PAGE_SIZE));

  return (
    <section id="snapshots" className="rel-mt-2">
      <Header as="h2" className="sol-section-title">
        <Icon name="images outline" />
        {i18next.t("Snapshots")}
        <span className="sol-badge">{snapshots.total}</span>
      </Header>
      <div className="sol-card">
        <Loader active={loading} inline="centered" style={{ margin: "1em auto" }} />
        <div style={{ opacity: loading ? 0.5 : 1, transition: "opacity 0.15s" }}>
          {!loading && snapshots.items.length === 0 && (
            <Message info style={{ margin: 0, borderRadius: 0 }}>
              {i18next.t("No snapshots.")}
            </Message>
          )}
          {snapshots.items.map((s) => {
            const { date, time } = splitDatetime(s.datetime);
            const fov = s.field_of_view;
            return (
              <div key={s.id} className="sol-snapshot-row">
                <div className="sol-snapshot-row-time">
                  <div className="sol-meta-label">
                    <Icon name="clock outline" />
                    {i18next.t("Observation time")}
                  </div>
                  <div className="sol-meta-value">{date}</div>
                  {time && <div className="text-muted">{time} UTC</div>}
                </div>
                <div className="sol-snapshot-row-fov">
                  <div className="sol-meta-label">
                    <Icon name="crosshairs" />
                    {i18next.t("Field of view")}
                  </div>
                  <div>
                    <span className="text-muted">X </span>
                    {fmtRange(fov?.bottom_left?.x, fov?.top_right?.x)} ″
                  </div>
                  <div>
                    <span className="text-muted">Y </span>
                    {fmtRange(fov?.bottom_left?.y, fov?.top_right?.y)} ″
                  </div>
                </div>
                <div className="sol-snapshot-row-actions">
                  {s.preview_url && (
                    <Button
                      as="a"
                      href={s.preview_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      basic
                      compact
                      size="small"
                      icon="image outline"
                      content={i18next.t("preview")}
                    />
                  )}
                  {s.data_url && (
                    <Button
                      as="a"
                      href={s.data_url}
                      primary
                      compact
                      size="small"
                      icon="download"
                      content={i18next.t("download")}
                    />
                  )}
                </div>
              </div>
            );
          })}
        </div>
      </div>
      {totalPages > 1 && (
        <div style={{ marginTop: "1.2em", textAlign: "center", overflowX: "auto" }}>
          <Pagination
            activePage={page}
            totalPages={totalPages}
            onPageChange={(_, d) => setPage(d.activePage)}
            boundaryRange={0}
            siblingRange={1}
            ellipsisItem={null}
            size="small"
          />
        </div>
      )}
    </section>
  );
}
