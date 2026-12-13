# Independent evaluation report

Output evaluated: `output.csv`  
Requests: **500**  
Verdicts: **500 pass / 0 fail / 0 incomplete**

The evaluator never imports the agent. Every metric below is recomputed from the supplied SQLite tables using the request's `as_of` cutoff. `incomplete` is used only when the supplied evidence cannot establish the claim; it is not a pass.

## Global checks

| check | state | reason |
| --- | --- | --- |
| output_header | pass | header matches contract |
| output_encoding | pass | UTF-8, LF line endings, single-line JSON cells |
| case_coverage | pass | 500 unique rows match the request file |

## Per-check results (all cases)

| check | pass | fail | incomplete |
| --- | ---: | ---: | ---: |
| schema_and_json | 500 | 0 | 0 |
| budget_reconciliation | 500 | 0 | 0 |
| allocation_references | 500 | 0 | 0 |
| scope_eligibility | 500 | 0 | 0 |
| ad_limit_capacity | 500 | 0 | 0 |
| primary_metric_consistency | 500 | 0 | 0 |
| secondary_metric_consistency | 500 | 0 | 0 |
| secondary_respected_in_plan | 500 | 0 | 0 |
| evidence_references_resolve | 500 | 0 | 0 |
| creative_claims_supported | 500 | 0 | 0 |
| comparison_validity | 500 | 0 | 0 |
| rationale_supported | 500 | 0 | 0 |
| objective_and_sample_support | 500 | 0 | 0 |
| no_unsupported_spending | 500 | 0 | 0 |

## Independent numeric constraint failures

| constraint | failing cases |
| --- | ---: |
| schema_and_json | 0 |
| budget_reconciliation | 0 |
| allocation_references | 0 |
| scope_eligibility | 0 |
| ad_limit_capacity | 0 |
| primary_metric_consistency | 0 |
| secondary_metric_consistency | 0 |
| secondary_respected_in_plan | 0 |
| evidence_references_resolve | 0 |
| creative_claims_supported | 0 |
| comparison_validity | 0 |
| rationale_supported | 0 |
| objective_and_sample_support | 0 |
| no_unsupported_spending | 0 |

## One verdict per scored case

| case_id | verdict | failed checks | incomplete checks | reason |
| --- | --- | --- | --- | --- |
| case_36 | pass | - | - | all independent checks pass |
| case_37 | pass | - | - | all independent checks pass |
| case_38 | pass | - | - | all independent checks pass |
| case_41 | pass | - | - | all independent checks pass |
| case_43 | pass | - | - | all independent checks pass |
| case_44 | pass | - | - | all independent checks pass |
| case_46 | pass | - | - | all independent checks pass |
| case_47 | pass | - | - | all independent checks pass |
| case_48 | pass | - | - | all independent checks pass |
| case_49 | pass | - | - | all independent checks pass |
| case_50 | pass | - | - | all independent checks pass |
| case_52 | pass | - | - | all independent checks pass |
| case_54 | pass | - | - | all independent checks pass |
| case_55 | pass | - | - | all independent checks pass |
| case_57 | pass | - | - | all independent checks pass |
| case_58 | pass | - | - | all independent checks pass |
| case_59 | pass | - | - | all independent checks pass |
| case_60 | pass | - | - | all independent checks pass |
| case_61 | pass | - | - | all independent checks pass |
| case_62 | pass | - | - | all independent checks pass |
| case_63 | pass | - | - | all independent checks pass |
| case_64 | pass | - | - | all independent checks pass |
| case_65 | pass | - | - | all independent checks pass |
| case_67 | pass | - | - | all independent checks pass |
| case_68 | pass | - | - | all independent checks pass |
| case_70 | pass | - | - | all independent checks pass |
| case_71 | pass | - | - | all independent checks pass |
| case_72 | pass | - | - | all independent checks pass |
| case_73 | pass | - | - | all independent checks pass |
| case_74 | pass | - | - | all independent checks pass |
| case_75 | pass | - | - | all independent checks pass |
| case_76 | pass | - | - | all independent checks pass |
| case_77 | pass | - | - | all independent checks pass |
| case_78 | pass | - | - | all independent checks pass |
| case_80 | pass | - | - | all independent checks pass |
| case_81 | pass | - | - | all independent checks pass |
| case_82 | pass | - | - | all independent checks pass |
| case_83 | pass | - | - | all independent checks pass |
| case_85 | pass | - | - | all independent checks pass |
| case_86 | pass | - | - | all independent checks pass |
| case_87 | pass | - | - | all independent checks pass |
| case_88 | pass | - | - | all independent checks pass |
| case_89 | pass | - | - | all independent checks pass |
| case_90 | pass | - | - | all independent checks pass |
| case_91 | pass | - | - | all independent checks pass |
| case_93 | pass | - | - | all independent checks pass |
| case_94 | pass | - | - | all independent checks pass |
| case_99 | pass | - | - | all independent checks pass |
| case_100 | pass | - | - | all independent checks pass |
| case_101 | pass | - | - | all independent checks pass |
| case_102 | pass | - | - | all independent checks pass |
| case_103 | pass | - | - | all independent checks pass |
| case_106 | pass | - | - | all independent checks pass |
| case_107 | pass | - | - | all independent checks pass |
| case_109 | pass | - | - | all independent checks pass |
| case_111 | pass | - | - | all independent checks pass |
| case_112 | pass | - | - | all independent checks pass |
| case_113 | pass | - | - | all independent checks pass |
| case_114 | pass | - | - | all independent checks pass |
| case_115 | pass | - | - | all independent checks pass |
| case_116 | pass | - | - | all independent checks pass |
| case_117 | pass | - | - | all independent checks pass |
| case_118 | pass | - | - | all independent checks pass |
| case_119 | pass | - | - | all independent checks pass |
| case_121 | pass | - | - | all independent checks pass |
| case_122 | pass | - | - | all independent checks pass |
| case_123 | pass | - | - | all independent checks pass |
| case_124 | pass | - | - | all independent checks pass |
| case_126 | pass | - | - | all independent checks pass |
| case_127 | pass | - | - | all independent checks pass |
| case_128 | pass | - | - | all independent checks pass |
| case_129 | pass | - | - | all independent checks pass |
| case_131 | pass | - | - | all independent checks pass |
| case_132 | pass | - | - | all independent checks pass |
| case_133 | pass | - | - | all independent checks pass |
| case_134 | pass | - | - | all independent checks pass |
| case_135 | pass | - | - | all independent checks pass |
| case_138 | pass | - | - | all independent checks pass |
| case_139 | pass | - | - | all independent checks pass |
| case_140 | pass | - | - | all independent checks pass |
| case_141 | pass | - | - | all independent checks pass |
| case_142 | pass | - | - | all independent checks pass |
| case_143 | pass | - | - | all independent checks pass |
| case_145 | pass | - | - | all independent checks pass |
| case_147 | pass | - | - | all independent checks pass |
| case_148 | pass | - | - | all independent checks pass |
| case_149 | pass | - | - | all independent checks pass |
| case_150 | pass | - | - | all independent checks pass |
| case_151 | pass | - | - | all independent checks pass |
| case_152 | pass | - | - | all independent checks pass |
| case_153 | pass | - | - | all independent checks pass |
| case_155 | pass | - | - | all independent checks pass |
| case_156 | pass | - | - | all independent checks pass |
| case_157 | pass | - | - | all independent checks pass |
| case_158 | pass | - | - | all independent checks pass |
| case_160 | pass | - | - | all independent checks pass |
| case_161 | pass | - | - | all independent checks pass |
| case_162 | pass | - | - | all independent checks pass |
| case_164 | pass | - | - | all independent checks pass |
| case_165 | pass | - | - | all independent checks pass |
| case_166 | pass | - | - | all independent checks pass |
| case_168 | pass | - | - | all independent checks pass |
| case_169 | pass | - | - | all independent checks pass |
| case_170 | pass | - | - | all independent checks pass |
| case_171 | pass | - | - | all independent checks pass |
| case_172 | pass | - | - | all independent checks pass |
| case_173 | pass | - | - | all independent checks pass |
| case_175 | pass | - | - | all independent checks pass |
| case_176 | pass | - | - | all independent checks pass |
| case_177 | pass | - | - | all independent checks pass |
| case_178 | pass | - | - | all independent checks pass |
| case_179 | pass | - | - | all independent checks pass |
| case_180 | pass | - | - | all independent checks pass |
| case_182 | pass | - | - | all independent checks pass |
| case_183 | pass | - | - | all independent checks pass |
| case_184 | pass | - | - | all independent checks pass |
| case_188 | pass | - | - | all independent checks pass |
| case_189 | pass | - | - | all independent checks pass |
| case_190 | pass | - | - | all independent checks pass |
| case_191 | pass | - | - | all independent checks pass |
| case_192 | pass | - | - | all independent checks pass |
| case_193 | pass | - | - | all independent checks pass |
| case_195 | pass | - | - | all independent checks pass |
| case_196 | pass | - | - | all independent checks pass |
| case_197 | pass | - | - | all independent checks pass |
| case_198 | pass | - | - | all independent checks pass |
| case_199 | pass | - | - | all independent checks pass |
| case_200 | pass | - | - | all independent checks pass |
| case_201 | pass | - | - | all independent checks pass |
| case_202 | pass | - | - | all independent checks pass |
| case_205 | pass | - | - | all independent checks pass |
| case_207 | pass | - | - | all independent checks pass |
| case_208 | pass | - | - | all independent checks pass |
| case_209 | pass | - | - | all independent checks pass |
| case_210 | pass | - | - | all independent checks pass |
| case_211 | pass | - | - | all independent checks pass |
| case_212 | pass | - | - | all independent checks pass |
| case_213 | pass | - | - | all independent checks pass |
| case_214 | pass | - | - | all independent checks pass |
| case_215 | pass | - | - | all independent checks pass |
| case_216 | pass | - | - | all independent checks pass |
| case_217 | pass | - | - | all independent checks pass |
| case_218 | pass | - | - | all independent checks pass |
| case_219 | pass | - | - | all independent checks pass |
| case_221 | pass | - | - | all independent checks pass |
| case_222 | pass | - | - | all independent checks pass |
| case_224 | pass | - | - | all independent checks pass |
| case_225 | pass | - | - | all independent checks pass |
| case_226 | pass | - | - | all independent checks pass |
| case_227 | pass | - | - | all independent checks pass |
| case_228 | pass | - | - | all independent checks pass |
| case_229 | pass | - | - | all independent checks pass |
| case_231 | pass | - | - | all independent checks pass |
| case_232 | pass | - | - | all independent checks pass |
| case_233 | pass | - | - | all independent checks pass |
| case_234 | pass | - | - | all independent checks pass |
| case_235 | pass | - | - | all independent checks pass |
| case_236 | pass | - | - | all independent checks pass |
| case_237 | pass | - | - | all independent checks pass |
| case_238 | pass | - | - | all independent checks pass |
| case_240 | pass | - | - | all independent checks pass |
| case_241 | pass | - | - | all independent checks pass |
| case_242 | pass | - | - | all independent checks pass |
| case_243 | pass | - | - | all independent checks pass |
| case_244 | pass | - | - | all independent checks pass |
| case_245 | pass | - | - | all independent checks pass |
| case_246 | pass | - | - | all independent checks pass |
| case_247 | pass | - | - | all independent checks pass |
| case_249 | pass | - | - | all independent checks pass |
| case_250 | pass | - | - | all independent checks pass |
| case_251 | pass | - | - | all independent checks pass |
| case_253 | pass | - | - | all independent checks pass |
| case_254 | pass | - | - | all independent checks pass |
| case_255 | pass | - | - | all independent checks pass |
| case_256 | pass | - | - | all independent checks pass |
| case_257 | pass | - | - | all independent checks pass |
| case_258 | pass | - | - | all independent checks pass |
| case_260 | pass | - | - | all independent checks pass |
| case_261 | pass | - | - | all independent checks pass |
| case_263 | pass | - | - | all independent checks pass |
| case_264 | pass | - | - | all independent checks pass |
| case_265 | pass | - | - | all independent checks pass |
| case_266 | pass | - | - | all independent checks pass |
| case_267 | pass | - | - | all independent checks pass |
| case_268 | pass | - | - | all independent checks pass |
| case_270 | pass | - | - | all independent checks pass |
| case_272 | pass | - | - | all independent checks pass |
| case_273 | pass | - | - | all independent checks pass |
| case_274 | pass | - | - | all independent checks pass |
| case_275 | pass | - | - | all independent checks pass |
| case_276 | pass | - | - | all independent checks pass |
| case_277 | pass | - | - | all independent checks pass |
| case_281 | pass | - | - | all independent checks pass |
| case_282 | pass | - | - | all independent checks pass |
| case_283 | pass | - | - | all independent checks pass |
| case_285 | pass | - | - | all independent checks pass |
| case_287 | pass | - | - | all independent checks pass |
| case_288 | pass | - | - | all independent checks pass |
| case_289 | pass | - | - | all independent checks pass |
| case_290 | pass | - | - | all independent checks pass |
| case_291 | pass | - | - | all independent checks pass |
| case_293 | pass | - | - | all independent checks pass |
| case_294 | pass | - | - | all independent checks pass |
| case_295 | pass | - | - | all independent checks pass |
| case_296 | pass | - | - | all independent checks pass |
| case_297 | pass | - | - | all independent checks pass |
| case_298 | pass | - | - | all independent checks pass |
| case_299 | pass | - | - | all independent checks pass |
| case_300 | pass | - | - | all independent checks pass |
| case_302 | pass | - | - | all independent checks pass |
| case_303 | pass | - | - | all independent checks pass |
| case_304 | pass | - | - | all independent checks pass |
| case_305 | pass | - | - | all independent checks pass |
| case_306 | pass | - | - | all independent checks pass |
| case_307 | pass | - | - | all independent checks pass |
| case_308 | pass | - | - | all independent checks pass |
| case_309 | pass | - | - | all independent checks pass |
| case_311 | pass | - | - | all independent checks pass |
| case_312 | pass | - | - | all independent checks pass |
| case_313 | pass | - | - | all independent checks pass |
| case_314 | pass | - | - | all independent checks pass |
| case_315 | pass | - | - | all independent checks pass |
| case_316 | pass | - | - | all independent checks pass |
| case_317 | pass | - | - | all independent checks pass |
| case_318 | pass | - | - | all independent checks pass |
| case_319 | pass | - | - | all independent checks pass |
| case_320 | pass | - | - | all independent checks pass |
| case_322 | pass | - | - | all independent checks pass |
| case_323 | pass | - | - | all independent checks pass |
| case_325 | pass | - | - | all independent checks pass |
| case_326 | pass | - | - | all independent checks pass |
| case_327 | pass | - | - | all independent checks pass |
| case_328 | pass | - | - | all independent checks pass |
| case_329 | pass | - | - | all independent checks pass |
| case_330 | pass | - | - | all independent checks pass |
| case_331 | pass | - | - | all independent checks pass |
| case_332 | pass | - | - | all independent checks pass |
| case_333 | pass | - | - | all independent checks pass |
| case_334 | pass | - | - | all independent checks pass |
| case_335 | pass | - | - | all independent checks pass |
| case_336 | pass | - | - | all independent checks pass |
| case_337 | pass | - | - | all independent checks pass |
| case_339 | pass | - | - | all independent checks pass |
| case_340 | pass | - | - | all independent checks pass |
| case_342 | pass | - | - | all independent checks pass |
| case_343 | pass | - | - | all independent checks pass |
| case_346 | pass | - | - | all independent checks pass |
| case_347 | pass | - | - | all independent checks pass |
| case_348 | pass | - | - | all independent checks pass |
| case_349 | pass | - | - | all independent checks pass |
| case_350 | pass | - | - | all independent checks pass |
| case_351 | pass | - | - | all independent checks pass |
| case_352 | pass | - | - | all independent checks pass |
| case_353 | pass | - | - | all independent checks pass |
| case_354 | pass | - | - | all independent checks pass |
| case_355 | pass | - | - | all independent checks pass |
| case_358 | pass | - | - | all independent checks pass |
| case_359 | pass | - | - | all independent checks pass |
| case_360 | pass | - | - | all independent checks pass |
| case_361 | pass | - | - | all independent checks pass |
| case_362 | pass | - | - | all independent checks pass |
| case_364 | pass | - | - | all independent checks pass |
| case_365 | pass | - | - | all independent checks pass |
| case_366 | pass | - | - | all independent checks pass |
| case_367 | pass | - | - | all independent checks pass |
| case_370 | pass | - | - | all independent checks pass |
| case_371 | pass | - | - | all independent checks pass |
| case_372 | pass | - | - | all independent checks pass |
| case_374 | pass | - | - | all independent checks pass |
| case_375 | pass | - | - | all independent checks pass |
| case_376 | pass | - | - | all independent checks pass |
| case_377 | pass | - | - | all independent checks pass |
| case_378 | pass | - | - | all independent checks pass |
| case_379 | pass | - | - | all independent checks pass |
| case_380 | pass | - | - | all independent checks pass |
| case_382 | pass | - | - | all independent checks pass |
| case_383 | pass | - | - | all independent checks pass |
| case_384 | pass | - | - | all independent checks pass |
| case_385 | pass | - | - | all independent checks pass |
| case_386 | pass | - | - | all independent checks pass |
| case_387 | pass | - | - | all independent checks pass |
| case_388 | pass | - | - | all independent checks pass |
| case_389 | pass | - | - | all independent checks pass |
| case_390 | pass | - | - | all independent checks pass |
| case_391 | pass | - | - | all independent checks pass |
| case_392 | pass | - | - | all independent checks pass |
| case_393 | pass | - | - | all independent checks pass |
| case_394 | pass | - | - | all independent checks pass |
| case_395 | pass | - | - | all independent checks pass |
| case_396 | pass | - | - | all independent checks pass |
| case_397 | pass | - | - | all independent checks pass |
| case_398 | pass | - | - | all independent checks pass |
| case_399 | pass | - | - | all independent checks pass |
| case_400 | pass | - | - | all independent checks pass |
| case_401 | pass | - | - | all independent checks pass |
| case_402 | pass | - | - | all independent checks pass |
| case_404 | pass | - | - | all independent checks pass |
| case_406 | pass | - | - | all independent checks pass |
| case_407 | pass | - | - | all independent checks pass |
| case_408 | pass | - | - | all independent checks pass |
| case_409 | pass | - | - | all independent checks pass |
| case_411 | pass | - | - | all independent checks pass |
| case_412 | pass | - | - | all independent checks pass |
| case_413 | pass | - | - | all independent checks pass |
| case_414 | pass | - | - | all independent checks pass |
| case_415 | pass | - | - | all independent checks pass |
| case_416 | pass | - | - | all independent checks pass |
| case_417 | pass | - | - | all independent checks pass |
| case_418 | pass | - | - | all independent checks pass |
| case_419 | pass | - | - | all independent checks pass |
| case_421 | pass | - | - | all independent checks pass |
| case_422 | pass | - | - | all independent checks pass |
| case_423 | pass | - | - | all independent checks pass |
| case_424 | pass | - | - | all independent checks pass |
| case_425 | pass | - | - | all independent checks pass |
| case_426 | pass | - | - | all independent checks pass |
| case_427 | pass | - | - | all independent checks pass |
| case_429 | pass | - | - | all independent checks pass |
| case_430 | pass | - | - | all independent checks pass |
| case_431 | pass | - | - | all independent checks pass |
| case_432 | pass | - | - | all independent checks pass |
| case_433 | pass | - | - | all independent checks pass |
| case_434 | pass | - | - | all independent checks pass |
| case_435 | pass | - | - | all independent checks pass |
| case_436 | pass | - | - | all independent checks pass |
| case_437 | pass | - | - | all independent checks pass |
| case_438 | pass | - | - | all independent checks pass |
| case_440 | pass | - | - | all independent checks pass |
| case_441 | pass | - | - | all independent checks pass |
| case_442 | pass | - | - | all independent checks pass |
| case_443 | pass | - | - | all independent checks pass |
| case_444 | pass | - | - | all independent checks pass |
| case_446 | pass | - | - | all independent checks pass |
| case_447 | pass | - | - | all independent checks pass |
| case_448 | pass | - | - | all independent checks pass |
| case_449 | pass | - | - | all independent checks pass |
| case_450 | pass | - | - | all independent checks pass |
| case_451 | pass | - | - | all independent checks pass |
| case_452 | pass | - | - | all independent checks pass |
| case_453 | pass | - | - | all independent checks pass |
| case_454 | pass | - | - | all independent checks pass |
| case_455 | pass | - | - | all independent checks pass |
| case_456 | pass | - | - | all independent checks pass |
| case_457 | pass | - | - | all independent checks pass |
| case_458 | pass | - | - | all independent checks pass |
| case_459 | pass | - | - | all independent checks pass |
| case_460 | pass | - | - | all independent checks pass |
| case_461 | pass | - | - | all independent checks pass |
| case_462 | pass | - | - | all independent checks pass |
| case_463 | pass | - | - | all independent checks pass |
| case_464 | pass | - | - | all independent checks pass |
| case_465 | pass | - | - | all independent checks pass |
| case_466 | pass | - | - | all independent checks pass |
| case_467 | pass | - | - | all independent checks pass |
| case_468 | pass | - | - | all independent checks pass |
| case_469 | pass | - | - | all independent checks pass |
| case_470 | pass | - | - | all independent checks pass |
| case_471 | pass | - | - | all independent checks pass |
| case_472 | pass | - | - | all independent checks pass |
| case_473 | pass | - | - | all independent checks pass |
| case_474 | pass | - | - | all independent checks pass |
| case_477 | pass | - | - | all independent checks pass |
| case_479 | pass | - | - | all independent checks pass |
| case_480 | pass | - | - | all independent checks pass |
| case_481 | pass | - | - | all independent checks pass |
| case_482 | pass | - | - | all independent checks pass |
| case_483 | pass | - | - | all independent checks pass |
| case_484 | pass | - | - | all independent checks pass |
| case_485 | pass | - | - | all independent checks pass |
| case_486 | pass | - | - | all independent checks pass |
| case_487 | pass | - | - | all independent checks pass |
| case_488 | pass | - | - | all independent checks pass |
| case_490 | pass | - | - | all independent checks pass |
| case_491 | pass | - | - | all independent checks pass |
| case_492 | pass | - | - | all independent checks pass |
| case_494 | pass | - | - | all independent checks pass |
| case_495 | pass | - | - | all independent checks pass |
| case_497 | pass | - | - | all independent checks pass |
| case_498 | pass | - | - | all independent checks pass |
| case_499 | pass | - | - | all independent checks pass |
| case_500 | pass | - | - | all independent checks pass |
| case_501 | pass | - | - | all independent checks pass |
| case_502 | pass | - | - | all independent checks pass |
| case_503 | pass | - | - | all independent checks pass |
| case_505 | pass | - | - | all independent checks pass |
| case_507 | pass | - | - | all independent checks pass |
| case_510 | pass | - | - | all independent checks pass |
| case_512 | pass | - | - | all independent checks pass |
| case_513 | pass | - | - | all independent checks pass |
| case_514 | pass | - | - | all independent checks pass |
| case_515 | pass | - | - | all independent checks pass |
| case_516 | pass | - | - | all independent checks pass |
| case_517 | pass | - | - | all independent checks pass |
| case_518 | pass | - | - | all independent checks pass |
| case_519 | pass | - | - | all independent checks pass |
| case_520 | pass | - | - | all independent checks pass |
| case_521 | pass | - | - | all independent checks pass |
| case_522 | pass | - | - | all independent checks pass |
| case_523 | pass | - | - | all independent checks pass |
| case_525 | pass | - | - | all independent checks pass |
| case_526 | pass | - | - | all independent checks pass |
| case_528 | pass | - | - | all independent checks pass |
| case_529 | pass | - | - | all independent checks pass |
| case_531 | pass | - | - | all independent checks pass |
| case_532 | pass | - | - | all independent checks pass |
| case_533 | pass | - | - | all independent checks pass |
| case_534 | pass | - | - | all independent checks pass |
| case_535 | pass | - | - | all independent checks pass |
| case_536 | pass | - | - | all independent checks pass |
| case_537 | pass | - | - | all independent checks pass |
| case_538 | pass | - | - | all independent checks pass |
| case_539 | pass | - | - | all independent checks pass |
| case_541 | pass | - | - | all independent checks pass |
| case_542 | pass | - | - | all independent checks pass |
| case_543 | pass | - | - | all independent checks pass |
| case_544 | pass | - | - | all independent checks pass |
| case_545 | pass | - | - | all independent checks pass |
| case_546 | pass | - | - | all independent checks pass |
| case_547 | pass | - | - | all independent checks pass |
| case_548 | pass | - | - | all independent checks pass |
| case_550 | pass | - | - | all independent checks pass |
| case_551 | pass | - | - | all independent checks pass |
| case_552 | pass | - | - | all independent checks pass |
| case_553 | pass | - | - | all independent checks pass |
| case_554 | pass | - | - | all independent checks pass |
| case_555 | pass | - | - | all independent checks pass |
| case_556 | pass | - | - | all independent checks pass |
| case_557 | pass | - | - | all independent checks pass |
| case_559 | pass | - | - | all independent checks pass |
| case_561 | pass | - | - | all independent checks pass |
| case_562 | pass | - | - | all independent checks pass |
| case_565 | pass | - | - | all independent checks pass |
| case_567 | pass | - | - | all independent checks pass |
| case_568 | pass | - | - | all independent checks pass |
| case_569 | pass | - | - | all independent checks pass |
| case_570 | pass | - | - | all independent checks pass |
| case_571 | pass | - | - | all independent checks pass |
| case_572 | pass | - | - | all independent checks pass |
| case_573 | pass | - | - | all independent checks pass |
| case_574 | pass | - | - | all independent checks pass |
| case_575 | pass | - | - | all independent checks pass |
| case_576 | pass | - | - | all independent checks pass |
| case_577 | pass | - | - | all independent checks pass |
| case_578 | pass | - | - | all independent checks pass |
| case_579 | pass | - | - | all independent checks pass |
| case_580 | pass | - | - | all independent checks pass |
| case_581 | pass | - | - | all independent checks pass |
| case_582 | pass | - | - | all independent checks pass |
| case_584 | pass | - | - | all independent checks pass |
| case_585 | pass | - | - | all independent checks pass |
| case_586 | pass | - | - | all independent checks pass |
| case_587 | pass | - | - | all independent checks pass |
| case_588 | pass | - | - | all independent checks pass |
| case_589 | pass | - | - | all independent checks pass |
| case_590 | pass | - | - | all independent checks pass |
| case_591 | pass | - | - | all independent checks pass |
| case_592 | pass | - | - | all independent checks pass |
| case_593 | pass | - | - | all independent checks pass |
| case_595 | pass | - | - | all independent checks pass |
| case_596 | pass | - | - | all independent checks pass |
| case_597 | pass | - | - | all independent checks pass |
| case_598 | pass | - | - | all independent checks pass |
| case_599 | pass | - | - | all independent checks pass |
| case_600 | pass | - | - | all independent checks pass |
| case_601 | pass | - | - | all independent checks pass |
| case_602 | pass | - | - | all independent checks pass |
| case_603 | pass | - | - | all independent checks pass |
| case_604 | pass | - | - | all independent checks pass |
| case_605 | pass | - | - | all independent checks pass |
| case_606 | pass | - | - | all independent checks pass |
| case_607 | pass | - | - | all independent checks pass |
| case_608 | pass | - | - | all independent checks pass |
| case_609 | pass | - | - | all independent checks pass |
| case_610 | pass | - | - | all independent checks pass |
| case_611 | pass | - | - | all independent checks pass |
| case_612 | pass | - | - | all independent checks pass |
| case_613 | pass | - | - | all independent checks pass |
| case_614 | pass | - | - | all independent checks pass |
| case_617 | pass | - | - | all independent checks pass |
| case_618 | pass | - | - | all independent checks pass |
| case_619 | pass | - | - | all independent checks pass |
| case_620 | pass | - | - | all independent checks pass |
| case_621 | pass | - | - | all independent checks pass |
| case_622 | pass | - | - | all independent checks pass |
| case_624 | pass | - | - | all independent checks pass |
| case_625 | pass | - | - | all independent checks pass |
| case_626 | pass | - | - | all independent checks pass |
| case_627 | pass | - | - | all independent checks pass |
| case_628 | pass | - | - | all independent checks pass |
| case_629 | pass | - | - | all independent checks pass |
| case_631 | pass | - | - | all independent checks pass |
| case_632 | pass | - | - | all independent checks pass |
| case_634 | pass | - | - | all independent checks pass |
| case_635 | pass | - | - | all independent checks pass |
| case_638 | pass | - | - | all independent checks pass |
| case_639 | pass | - | - | all independent checks pass |
| case_640 | pass | - | - | all independent checks pass |
| case_641 | pass | - | - | all independent checks pass |
| case_642 | pass | - | - | all independent checks pass |
| case_643 | pass | - | - | all independent checks pass |
