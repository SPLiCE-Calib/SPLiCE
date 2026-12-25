function M = readmatrix (file)
  % Stand-in for MATLAB readmatrix (numeric text files, comma or space separated).
  fid = fopen (file, "r"); txt = fread (fid, Inf, "char=>char")'; fclose (fid);
  txt = strrep (txt, ",", " ");
  rows = strsplit (strtrim (txt), "\n");
  M = cell2mat (cellfun (@(r) sscanf (r, "%f")', rows(:), "UniformOutput", false));
end
