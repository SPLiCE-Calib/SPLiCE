function varargout = fprintf (varargin)
  % MATLAB flushes files opened with 'a' or 'w' after each write; Octave does not.
  % Part 2 of the main script leaves its file open and reads it again in Part 4.
  [varargout{1:nargout}] = builtin ("fprintf", varargin{:});
  if nargin > 1 && isnumeric (varargin{1}) && varargin{1} > 2
    fflush (varargin{1});
  end
end
