function img = insertShape (img, ~, c, varargin)
  % Stand-in for MATLAB insertShape: draws yellow circles [x y r].
  if size (img, 3) == 1, img = repmat (img, [1 1 3]); end
  [h, w, ~] = size (img); [X, Y] = meshgrid (1:w, 1:h); rgb = [255 255 0];
  for k = 1:rows (c)
    m = abs (hypot (X - c(k,1), Y - c(k,2)) - c(k,3)) < 1;
    for q = 1:3, p = img(:,:,q); p(m) = rgb(q); img(:,:,q) = p; end
  end
end
