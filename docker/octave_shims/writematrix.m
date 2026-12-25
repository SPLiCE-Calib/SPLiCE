function writematrix (M, file, varargin)
  % Stand-in for MATLAB writematrix (15 significant digits, optional Delimiter).
  sep = ",";
  if numel (varargin) == 2, sep = varargin{2}; end
  dlmwrite (file, M, "delimiter", sep, "precision", "%.15g");
end
