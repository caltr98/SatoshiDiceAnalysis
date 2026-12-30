SET threads=1;
SET memory_limit='256MiB';
SET temp_directory='history/chain/tmp';
SET max_temp_directory_size='20GiB';
SET preserve_insertion_order=false;
SET enable_external_file_cache=true;
SET disable_parquet_prefetching=false;
SET prefetch_all_parquet_files=true;
CREATE MACRO checked(ok,msg) AS CASE WHEN coalesce(ok,false) THEN true ELSE error(msg) END;
SELECT checked(current_setting('enable_external_file_cache') AND current_setting('prefetch_all_parquet_files')
  AND NOT current_setting('disable_parquet_prefetching'),'local parquet prefetch and file cache');
SELECT checked(version()='v1.5.5','DuckDB version');
CREATE TABLE target_tx AS FROM 'history/chain/multi-targets.parquet';
SELECT checked(count(*)=55120 AND countif(block_height>845676)=2228 AND sum(targets)=2756803,
 'all target transactions across the export boundary') FROM target_tx;
