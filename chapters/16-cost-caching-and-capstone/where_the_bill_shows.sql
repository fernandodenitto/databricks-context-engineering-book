-- Chapter 16: two questions to the system tables of Unity Gateway. They cost no tokens, only a few seconds of SQL.
-- Both ran on Free Edition on 27 December 2026. The cost table shows list prices there, although nothing is paid.

-- 1. How many tokens did each model read, take from its cache, and write, per day?
SELECT CAST(event_time AS DATE) AS day,
       endpoint_name,
       COUNT(*) AS requests,
       SUM(input_tokens) AS tokens_in,
       SUM(token_details.cache_read_input_tokens) AS from_cache,
       SUM(output_tokens) AS tokens_out,
       SUM(token_details.output_reasoning_tokens) AS reasoning,
       MEDIAN(time_to_first_byte_ms) AS median_ms_to_first_byte
FROM system.ai_gateway.usage
WHERE event_time >= date_sub(current_date(), 7) AND status_code = 200
GROUP BY ALL
ORDER BY day DESC, tokens_in DESC;

-- 2. What did they cost at list price, per kind of token? The dollars per million show the price that was really applied.
SELECT pricing_info.model AS model,
       pricing_info.token_type AS token_type,
       SUM(usage_quantity) AS tokens,
       SUM(cost_info.list_cost) AS dollars,
       ROUND(1000000 * SUM(cost_info.list_cost) / SUM(usage_quantity), 3)
         AS dollars_per_million
FROM system.ai_gateway.cost
WHERE event_time >= date_sub(current_date(), 7)
  AND charge_type = 'USAGE' AND usage_unit = 'TOKEN'
GROUP BY ALL
ORDER BY dollars DESC;
