// Eight neighbours, separable Sobel smoothing across the gradient.
float dwHeight(vec2 uv) {
    vec4 c = texture2D(u_DiffuseMap, uv);
    return dot(c.rgb,vec3(0.299,0.587,0.114));
}
vec3 dwRelief(vec2 uv, vec2 pixel, float limit) {
    vec2 x=vec2(pixel.x,0.0), y=vec2(0.0,pixel.y);
    float a=dwHeight(uv-x-y), b=dwHeight(uv-y), c=dwHeight(uv+x-y);
    float d=dwHeight(uv-x), f=dwHeight(uv+x);
    float g=dwHeight(uv-x+y), h=dwHeight(uv+y), i=dwHeight(uv+x+y);
    vec2 slope=vec2(a+2.0*d+g-c-2.0*f-i,a+2.0*b+c-g-2.0*h-i)*0.25;
    float m=length(slope);
    float noise=abs(a+c+g+i-b-d-f-h)*0.25;
    float response=smoothstep(0.014,0.11,m)*(1.0-smoothstep(0.04,0.24,noise));
    vec2 grad=slope*(response*min(limit,0.22)/max(m,0.18));
    return normalize(vec3(grad,1.0));
}
