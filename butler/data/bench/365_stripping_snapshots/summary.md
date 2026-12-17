# solset read performance: 365 records

cold = try #1; warm = the remaining tries. Times are request durations in ms.

### GET /api/solset/<pid> (one record per snapshots length, consecutive fetches)

| snapshots | MB/response | cold ms | warm median ms | warm min ms | warm max ms | all median ms | errors |
|---:|---:|---:|---:|---:|---:|---:|---:|
| 1000 | 0.00 | 204 | 78 | 74 | 81 | 79 | 0 |
| 2000 | 0.00 | 157 | 116 | 108 | 134 | 120 | 0 |
| 3000 | 0.00 | 171 | 133 | 132 | 138 | 134 | 0 |
| 4000 | 0.00 | 212 | 166 | 163 | 168 | 167 | 0 |
| 5000 | 0.00 | 262 | 182 | 181 | 184 | 182 | 0 |
| 6000 | 0.00 | 364 | 223 | 218 | 229 | 229 | 0 |
| 7000 | 0.00 | 296 | 240 | 237 | 244 | 241 | 0 |
| 8000 | 0.00 | 405 | 288 | 287 | 295 | 289 | 0 |
| 9000 | 0.00 | 352 | 298 | 296 | 304 | 298 | 0 |
| 9999 | 0.00 | 370 | 335 | 333 | 336 | 335 | 0 |

### Fixture generation / load / indexing

| snapshots | file MB | generate s | load s | index wait s | indexed |
|---:|---:|---:|---:|---:|---:|
| 1000 | 104 | 2 | 138 | 1 | 365 |
| 2000 | 207 | 4 | 231 | 1 | 365 |
| 3000 | 311 | 6 | 332 | 1 | 365 |
| 4000 | 414 | 8 | 427 | 1 | 365 |
| 5000 | 518 | 10 | 512 | 1 | 365 |
| 6000 | 621 | 12 | 590 | 1 | 365 |
| 7000 | 724 | 14 | 683 | 1 | 365 |
| 8000 | 828 | 16 | 793 | 1 | 365 |
| 9000 | 931 | 19 | 863 | 1 | 365 |
| 9999 | 1035 | 20 | 936 | 1 | 365 |
