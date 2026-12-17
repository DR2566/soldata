# solset read performance: 365 records

cold = try #1; warm = the remaining tries. Times are request durations in ms.

### GET /api/solset/<pid> (one record per snapshots length, consecutive fetches)

| snapshots | MB/response | cold ms | warm median ms | warm min ms | warm max ms | all median ms | errors |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 1000 | 0.00 | 144 | 41 | 40 | 44 | 41 | 0 |
| 2000 | 0.00 | 49 | 43 | 41 | 45 | 44 | 0 |
| 3000 | 0.00 | 63 | 41 | 40 | 46 | 41 | 0 |
| 4000 | 0.00 | 49 | 43 | 41 | 51 | 45 | 0 |
| 5000 | 0.00 | 50 | 41 | 39 | 42 | 42 | 0 |
| 6000 | 0.00 | 64 | 46 | 43 | 52 | 48 | 0 |
| 7000 | 0.00 | 75 | 42 | 41 | 43 | 43 | 0 |
| 8000 | 0.00 | 70 | 41 | 40 | 46 | 42 | 0 |
| 9000 | 0.00 | 64 | 49 | 41 | 53 | 53 | 0 |
| 9999 | 0.00 | 92 | 42 | 40 | 51 | 44 | 0 |

### Fixture generation / load / indexing

| snapshots | file MB | generate s | load s | index wait s | indexed |
|---:|---:|---:|---:|---:|---:|
| 1000 | 104 | 2 | 78 | 0 | 365 |
| 2000 | 207 | 4 | 113 | 1 | 365 |
| 3000 | 311 | 6 | 154 | 1 | 365 |
| 4000 | 414 | 8 | 194 | 0 | 365 |
| 5000 | 518 | 10 | 236 | 0 | 365 |
| 6000 | 621 | 12 | 268 | 0 | 365 |
| 7000 | 724 | 14 | 308 | 1 | 365 |
| 8000 | 828 | 16 | 335 | 1 | 365 |
| 9000 | 931 | 18 | 370 | 1 | 365 |
| 9999 | 1035 | 19 | 411 | 0 | 365 |
