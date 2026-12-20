SET threads=2;
SET memory_limit='4GB';
SET temp_directory='spill/tmp';
SET preserve_insertion_order=false;
SET autoinstall_known_extensions=false;
SET autoload_known_extensions=false;
CREATE MACRO checked(ok,msg) AS CASE WHEN coalesce(ok,false) THEN true ELSE error(msg) END;
