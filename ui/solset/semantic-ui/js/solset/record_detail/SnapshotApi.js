import axios from "axios";

/**
 * Thin client for the snapshot REST API (common/snapshot), the same idea as
 * a per-entity CRUD class: components call this, never axios directly.
 */
export class SnapshotApi {
  constructor(pid) {
    this.base = `/api/solset/${encodeURIComponent(pid)}/snapshots`;
  }

  /** @returns {Promise<{items: object[], total: number}>} */
  async getSnapshots({ page = 1, size = 20 } = {}) {
    const resp = await axios.get(this.base, { params: { page, size } });
    const { hits, total } = resp.data.hits;
    return { items: hits, total };
  }
}
