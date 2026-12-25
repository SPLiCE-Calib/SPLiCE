% Noise-free data: do the released cost functions notice a shift of the LiDAR
% along its own z axis (the vertical)? Uses the authors' two error functions.
K = [157.7666572378147,0,163.23651892984847; 0,160.97657447313924,161.98825486428757; 0,0,1];
R = [0 -1 0; 0 0 -1; 1 0 0] * [cosd(6) -sind(6) 0; sind(6) cosd(6) 0; 0 0 1];
t = [10; 25; -15]; h = 170; d0 = 526; dy = 199; L = 300;
proj = @(X) ((K * (R * X + t))(1:2) / (K * (R * X + t))(3))';
P = {}; Q = {};
for th = 8:4:44
  X = @(s, z) [d0 + s * sind(th); -dy + s * cosd(th); z];
  l = [];
  for s = [0 L 2*L], l(end+1,:) = [proj(X(s,-h)) proj(X(s,520-h))]; end
  for z = [520 250 0] - h, l(end+1,:) = [proj(X(0,z)) proj(X(2*L,z))]; end
  P{end+1} = [X(0,0) X(L,0) X(2*L,0)]'; Q{end+1} = l;
end
printf ("%-34s %14s %14s\n", "change of the true extrinsic", "stage 1 cost", "stage 2 cost");
D = {"none", [0;0;0]; "100 mm along LiDAR z (vertical)", R(:,3)*100; ...
     "10 mm along LiDAR x", R(:,1)*10; "10 mm along LiDAR y", R(:,2)*10};
for k = 1:rows (D)
  tt = t + D{k,2};
  printf ("%-34s %14.6g %14.6g\n", D{k,1}, error_function_with (R, tt, P, Q, K), ...
          function_error_second (R, tt, P, Q, K));
end
s = 1.7;
printf ("%-34s %14.6g %14.6g\n", "R and t both times 1.7", error_function_with (s*R, s*t, P, Q, K), ...
        function_error_second (s*R, s*t, P, Q, K));
