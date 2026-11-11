import axios, { AxiosInstance, AxiosRequestConfig, AxiosResponse } from "axios";

export const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || "https://api.supportpilot.io/v1";

class ApiClient {
    private client: AxiosInstance;

    constructor() {
        this.client = axios.create({
            baseURL: API_BASE_URL,
            headers: {
                "Content-Type": "application/json",
            },
            timeout: 30000,
        });

        // Request interceptor for multi-tenant auth and headers
        this.client.interceptors.request.use(
            (config) => {
                if (typeof window !== "undefined") {
                    const token = localStorage.getItem("sp_auth_token");
                    const tenantId = localStorage.getItem("sp_tenant_id");

                    if (token) {
                        config.headers.Authorization = `Bearer ${token}`;
                    }
                    if (tenantId) {
                        config.headers["X-Tenant-ID"] = tenantId;
                    }
                }
                return config;
            },
            (error) => Promise.reject(error)
        );

        // Response interceptor for error handling
        this.client.interceptors.response.use(
            (response) => response,
            (error) => {
                if (error.response?.status === 401) {
                    if (typeof window !== "undefined") {
                        window.location.href = "/auth/login";
                    }
                }
                return Promise.reject(error);
            }
        );
    }

    public async get<T>(url: string, config?: AxiosRequestConfig): Promise<T> {
        const response: AxiosResponse<T> = await this.client.get(url, config);
        return response.data;
    }

    public async post<T>(url: string, data?: any, config?: AxiosRequestConfig): Promise<T> {
        const response: AxiosResponse<T> = await this.client.post(url, data, config);
        return response.data;
    }

    public async put<T>(url: string, data?: any, config?: AxiosRequestConfig): Promise<T> {
        const response: AxiosResponse<T> = await this.client.put(url, data, config);
        return response.data;
    }

    public async delete<T>(url: string, config?: AxiosRequestConfig): Promise<T> {
        const response: AxiosResponse<T> = await this.client.delete(url, config);
        return response.data;
    }
}

export const api = new ApiClient();