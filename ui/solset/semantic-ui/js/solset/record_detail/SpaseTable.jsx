import React from "react";
import { Header, Icon } from "semantic-ui-react";
import { i18next } from "@translations/i18next";

// Styles live in assets/less/site/globals/site.overrides ("Record detail components").

/** Vocabulary reference: localized title when the UI provides it, else the untouched id. */
const vocabularyTitle = (ref, uiRef) => {
  if (!ref) return null;
  if (uiRef?.title_l10n) return uiRef.title_l10n;
  if (!ref.id) return null;
  // The id is shown unchanged; <wbr/> only allows the browser to wrap after a "/".
  return (
    <span className="sol-id">
      {ref.id.split("/").map((part, i, parts) => (
        <React.Fragment key={i}>
          {part}
          {i < parts.length - 1 && "/"}
          {i < parts.length - 1 && <wbr />}
        </React.Fragment>
      ))}
    </span>
  );
};

const formatDuration = (start, stop) => {
  const minutes = Math.round((new Date(stop) - new Date(start)) / 60000);
  if (!(minutes > 0)) return null;
  const h = Math.floor(minutes / 60);
  const m = minutes % 60;
  if (!h) return `${m} min`;
  return m ? `${h} h ${m} min` : `${h} h`;
};

/** Polymorphic Wave: the shape depends on WaveQuantity. */
const waveInfo = (wave) => {
  if (!wave) return null;
  const isWavelength = wave.WaveQuantity === "Wavelength";
  const range = isWavelength ? wave.WavelengthRange : wave.FrequencyRange;
  if (!range) return null;
  return {
    label: isWavelength ? "Wavelength" : "Frequency",
    value: `${range.Low} – ${range.High} ${range.Units ?? ""}`.trim(),
  };
};

function Item({ icon, label, children }) {
  return (
    <div className="sol-meta-item">
      <div className="sol-meta-label">
        <Icon name={icon} />
        {i18next.t(label)}
      </div>
      <div className="sol-meta-value">{children}</div>
    </div>
  );
}

/**
 * @param spase  raw metadata.spase (API values)
 * @param uiSpase  record.ui.spase (localized values / vocabulary titles)
 */
export default function SpaseTable({ spase, uiSpase }) {
  if (!spase) return null;

  const observatory = vocabularyTitle(spase.Observatory, uiSpase?.Observatory);
  const instrument = vocabularyTitle(spase.Instrument, uiSpase?.Instrument);
  const wave = waveInfo(spase.Parameter?.Wave);

  const start = uiSpase?.StartDate_l10n_long ?? spase.StartDate;
  const stop = uiSpase?.StopDate_l10n_long ?? spase.StopDate;
  const duration =
    spase.StartDate && spase.StopDate
      ? formatDuration(spase.StartDate, spase.StopDate)
      : null;

  // Enum values are shown exactly as stored: not translated, not reformatted.
  const tags = [
    spase.MeasurementType,
    spase.PhenomenonType,
    spase.ProviderProcessingLevel,
    spase.Keyword,
  ].filter(Boolean);

  return (
    <section id="spase-details" className="rel-mt-2">
      <Header as="h2" className="sol-section-title">
        <Icon name="sun outline" />
        {i18next.t("SPASE metadata")}
      </Header>
      <div className="sol-card sol-card-padded">
        <div className="sol-meta-grid">
          {observatory && (
            <Item icon="building outline" label="Observatory">
              {observatory}
            </Item>
          )}
          {instrument && (
            <Item icon="camera" label="Instrument">
              {instrument}
            </Item>
          )}
          {wave && (
            <Item icon="signal" label={wave.label}>
              {wave.value}
            </Item>
          )}
          {(start || stop) && (
            <Item icon="clock outline" label="Time range">
              {start}
              <div className="text-muted" style={{ fontSize: "0.8em", fontWeight: 400 }}>
                → {stop}
                {duration && ` · ${duration}`}
              </div>
            </Item>
          )}
        </div>
        {tags.length > 0 && (
          <div className="sol-chips">
            {tags.map((tag) => (
              <span key={tag} className="sol-chip">
                {tag}
              </span>
            ))}
          </div>
        )}
      </div>
    </section>
  );
}
