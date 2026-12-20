SET threads=8;
SET memory_limit='64GiB';
SET temp_directory='scratch';
SET max_temp_directory_size='20GiB';
SET preserve_insertion_order=false;
SET enable_external_file_cache=true;
SET autoinstall_known_extensions=false;
SET autoload_known_extensions=false;
CREATE MACRO checked(ok,msg) AS CASE WHEN coalesce(ok,false) THEN true ELSE error(msg) END;
