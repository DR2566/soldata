# solset read performance: 365 records

cold = try #1; warm = the remaining tries. Times are request durations in ms.

### GET /api/solset/<pid> (one record per snapshots length, consecutive fetches)

| snapshots | MB/response | cold ms | warm median ms | warm min ms | warm max ms | all median ms | errors |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 1000 | 0.28 | 148 | 70 | 69 | 78 | 70 | 0 |
| 2000 | 0.55 | 178 | 95 | 91 | 99 | 97 | 0 |
| 3000 | 0.82 | 154 | 122 | 119 | 123 | 122 | 0 |
| 4000 | 1.09 | 254 | 159 | 151 | 187 | 160 | 0 |
| 5000 | 1.36 | 220 | 189 | 187 | 193 | 190 | 0 |
| 6000 | 1.64 | 256 | 206 | 205 | 209 | 206 | 0 |
| 7000 | 1.91 | 269 | 237 | 233 | 240 | 238 | 0 |
| 8000 | 2.27 | 383 | 294 | 293 | 297 | 295 | 0 |
| 9000 | 2.45 | 343 | 296 | 294 | 302 | 298 | 0 |
| 9999 | 2.72 | 369 | 323 | 322 | 328 | 324 | 0 |

### Fixture generation / load / indexing

| snapshots | file MB | generate s | load s | index wait s | indexed |
|---:|---:|---:|---:|---:|---:|
| 1000 | 100 | 1 | 142 | 1 | 365 |
| 2000 | 199 | 3 | 228 | 1 | 365 |
| 3000 | 298 | 5 | 322 | 1 | 365 |
| 4000 | 397 | 6 | 409 | 1 | 365 |
| 5000 | 496 | 8 | 498 | 2 | 365 |
| 6000 | 596 | 9 | 583 | 0 | 365 |
| 7000 | 695 | 11 | 660 | 2 | 365 |
| 8000 | 794 | 13 | 748 | 0 | 365 |
| 9000 | 893 | 15 | 831 | 2 | 365 |
| 9999 | 992 | 16 | 924 | 1 | 365 |
